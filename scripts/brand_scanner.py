#!/usr/bin/env python3
"""
Brand Mention Scanner — prüft die Sichtbarkeit einer Marke auf Plattformen, aus
denen KI-Systeme ihr Entitätswissen ziehen.

nonlest-Fassung. Der Upstream rief nur Wikipedia und Wikidata wirklich ab; für
YouTube, Reddit, LinkedIn und die Bewertungsportale erzeugte er lediglich
Suchlinks — und gab dabei `has_channel: False`, `has_subreddit: False`,
`has_company_page: False` zurück, obwohl nie nachgesehen wurde. Damit behauptete
ein bezahlter Report die Abwesenheit von Profilen, die es geben kann. Das ist
korrigiert:

* **Nie „nein" ohne Prüfung.** Jede Plattform trägt `geprueft` (bool) und
  `gefunden` (`True`/`False`/`None`). `None` heißt ausdrücklich „nicht geprüft".
* **Der Score zählt nur Geprüftes.** Fehlt ein Zugang, entfallen die Punkte der
  Plattform aus Zähler UND Nenner (Renormierung). Ein Score aus 30 von 100
  prüfbaren Punkten wird als solcher ausgewiesen, statt 70 Punkte als „nicht
  erfüllt" zu unterstellen.
* **Belege statt Behauptungen.** Jeder Treffer führt die URLs mit, auf die er
  sich stützt.

Prüfwege (alle ohne KI-Modell, rein deterministisch):

| Plattform          | Weg                                                      |
|--------------------|----------------------------------------------------------|
| Wikipedia de+en    | MediaWiki-API, exakter Titelabgleich                     |
| Wikidata           | wbsearchentities, exakter Label-/Alias-Abgleich           |
| Reddit             | offizielle API (OAuth), sonst Google-`site:`-Abfrage      |
| YouTube            | Data API v3, sonst Google-`site:`-Abfrage                 |
| LinkedIn           | nur Google-`site:`-Abfrage (keine öffentliche Such-API)    |
| Bewertungsportale  | Google-`site:`-Abfragen (Trustpilot, G2, ProvenExpert …)   |
| GitHub, Stack Exchange, OpenStreetMap | freie APIs, unbewertet (s. u.)         |

LinkedIn und die Portale werden über **Googles Index** gezählt, nicht durch
Auslesen der Seiten selbst — deren Nutzungsbedingungen verbieten das Scraping.

Vorbedingungen (jeweils optional, Ausfall wird ausgewiesen):
  DATAFORSEO_LOGIN / DATAFORSEO_PASSWORD   für alle Google-`site:`-Abfragen
  YOUTUBE_API_KEY                          echte YouTube-Prüfung
  REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET  echte Reddit-Prüfung
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = "nonlest-brand-scanner/2.0 (+https://nonlest.de)"
TIMEOUT = 20

# Punktbudget je Plattform. Summe 100. Quelle: docs/scoring-methodology.md.
# Wird eine Plattform nicht geprueft, fallen ihre Punkte aus Zaehler UND Nenner.
BUDGET = {
    "wikipedia": 30,
    "branchenquellen": 25,
    "reddit": 20,
    "youtube": 15,
    "linkedin": 10,
}

# Google-`site:`-Abfragen fuer die Branchen- und Bewertungsquellen.
# Je Fundstelle 5 Punkte, gedeckelt auf das Budget.
BRANCHEN_SEITEN = [
    ("Trustpilot", "trustpilot.com"),
    ("ProvenExpert", "provenexpert.de"),
    ("G2", "g2.com"),
    ("Capterra", "capterra.de"),
    ("Sortlist", "sortlist.de"),
    ("Clutch", "clutch.co"),
]

# Freie Zusatzpruefungen. Bewusst OHNE Punkte: ob GitHub oder OpenStreetMap
# relevant ist, haengt an der Branche. Ein Sanitaerbetrieb ohne GitHub-Konto ist
# nicht schlechter sichtbar — eine Bewertung waere Willkuer. Sie stehen als
# Befund im Bericht, nicht in der Note.
ZUSATZ_UNBEWERTET = True


# ---------------------------------------------------------------- Hilfsmittel

def _normalisiere(text: str) -> str:
    """Für Titelvergleiche: Akzente, Satzzeichen und Großschreibung entfernen."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return "".join(c for c in text.casefold() if c.isalnum() or c.isspace()).strip()


def _hole_json(url: str, headers: dict | None = None, daten: bytes | None = None,
               timeout: int = TIMEOUT) -> dict | None:
    """GET/POST mit JSON-Antwort. Bei jedem Fehler None — der Aufrufer weist das
    als „nicht geprüft" aus, statt eine Abwesenheit zu behaupten."""
    kopf = {"User-Agent": UA, "Accept": "application/json"}
    kopf.update(headers or {})
    req = urllib.request.Request(url, data=daten, headers=kopf,
                                method="POST" if daten else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError,
            TimeoutError, OSError):
        return None


def _nennt_marke(text: str, marke: str) -> bool:
    """Kommt die Marke im Text wirklich vor? (Wortgrenzen-tolerant)

    Nötig, weil Googles `site:`-Abfrage mit Anführungszeichen trotzdem lose
    matcht. Verglichen wird normalisiert, damit `nonlest`, `Nonlest` und
    `/agency/nonlest` gleich behandelt werden. URL-Trenner werden zu Leerzeichen,
    sonst verschmilzt ein Slug mit dem Pfad und der Treffer geht verloren.
    """
    ziel = _normalisiere(marke)
    if not ziel:
        return False
    haystack = _normalisiere(
        text.replace("/", " ").replace("-", " ").replace("_", " ").replace(".", " ")
    )
    return f" {ziel} " in f" {haystack} "


def _leer(plattform: str, grund: str, budget_key: str | None = None) -> dict:
    """Ergebnis für eine Plattform, die NICHT geprüft werden konnte."""
    return {
        "plattform": plattform,
        "geprueft": False,
        "gefunden": None,
        "grund": grund,
        "belege": [],
        "punkte": None,
        "punkte_max": BUDGET.get(budget_key or "", None),
        "hinweis": "Nicht geprüft — dieser Punkt zählt weder positiv noch negativ.",
    }


# ------------------------------------------------------------- Zugangsdaten

def zugangsdaten() -> dict:
    """Keys aus der Umgebung bzw. aus den .env-Dateien der Werkzeuge lesen.

    `~/.config/seo-agi/.env` wird mitgelesen, weil die DataForSEO-Zugangsdaten
    dort für das SEO-Briefing bereits hinterlegt sind — zweimal pflegen wäre
    eine Fehlerquelle.
    """
    werte: dict[str, str] = {}
    for pfad in (Path.home() / ".config" / "seo-agi" / ".env",
                 Path.home() / ".config" / "geo-seo" / ".env"):
        if not pfad.exists():
            continue
        try:
            for zeile in pfad.read_text(encoding="utf-8").splitlines():
                zeile = zeile.strip()
                if zeile and not zeile.startswith("#") and "=" in zeile:
                    k, _, v = zeile.partition("=")
                    v = v.strip().strip('"').strip("'")
                    if v:
                        werte.setdefault(k.strip(), v)
        except OSError:
            pass
    for k in ("DATAFORSEO_LOGIN", "DATAFORSEO_PASSWORD", "YOUTUBE_API_KEY",
              "REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET"):
        if os.environ.get(k):
            werte[k] = os.environ[k]
    return werte


# --------------------------------------------------- Google-`site:`-Abfragen

class SerpZaehler:
    """Zählt Fundstellen je Plattform über die Google-Suche (DataForSEO).

    Der Weg über den Suchindex ist der einzige, der LinkedIn, Trustpilot und G2
    zulässig erfasst: Abgefragt wird Google, nicht die Plattform.
    """

    BASE = "https://api.dataforseo.com/v3/serp/google/organic/live/advanced"
    # Preis je Live-Advanced-Abfrage, Stand 11.08.2026 — nur Groessenordnung.
    PREIS_JE_ABFRAGE = 0.002

    def __init__(self, login: str, password: str, location_code: int = 2276,
                 language_code: str = "de"):
        token = base64.b64encode(f"{login}:{password}".encode()).decode()
        self.auth = f"Basic {token}"
        self.location_code = location_code
        self.language_code = language_code
        self.abfragen = 0

    @property
    def kosten(self) -> float:
        return round(self.abfragen * self.PREIS_JE_ABFRAGE, 4)

    def zaehle(self, site: str, marke: str, extra: str = "",
               nachweis: str = "text") -> dict | None:
        """`site:<domain> "<marke>"` abfragen. None = Abfrage fehlgeschlagen.

        `nachweis="url"` für **Profilseiten** (LinkedIn-Unternehmen, Clutch,
        Sortlist, Trustpilot): dort ist der Nachweis der Slug in der URL. Eine
        fremde LinkedIn-Seite nennt die Marke gern im Beschreibungstext unter
        „ähnliche Unternehmen" — gemessen an `linkedin.com/company/unevagmbh`,
        das so als Beleg für nonlest durchging.

        `nachweis="text"` für **Diskussionsplattformen** (Reddit, YouTube): dort
        steht die Marke im Titel oder Anriss, nicht in der URL.
        """
        begriff = f'site:{site} "{marke}"' + (f" {extra}" if extra else "")
        nutzlast = json.dumps([{
            "keyword": begriff,
            "location_code": self.location_code,
            "language_code": self.language_code,
            "depth": 10,
            "se_type": "organic",
        }]).encode("utf-8")
        antwort = _hole_json(self.BASE, {"Authorization": self.auth,
                                         "Content-Type": "application/json"},
                             daten=nutzlast, timeout=45)
        self.abfragen += 1
        if not antwort:
            return None
        # Fehler kommen mit HTTP 200 und status_code != 20000.
        if antwort.get("status_code") not in (20000, None):
            return None
        aufgaben = antwort.get("tasks") or []
        ergebnis = (aufgaben[0].get("result") if aufgaben else None) or []
        if not ergebnis:
            return {"begriff": begriff, "treffer": 0, "urls": []}
        posten = [p for p in (ergebnis[0].get("items") or [])
                  if p.get("type") == "organic" and p.get("url")]
        # Google nimmt Anfuehrungszeichen als Wunsch, nicht als Bedingung: die
        # Abfrage site:reddit.com "nonlest" lieferte einen Thread ueber
        # Umami-Tracking, site:linkedin.com/company "nonlest" eine fremde GmbH.
        # Ungefiltert erzeugen solche Treffer Punkte. Gezaehlt wird deshalb nur,
        # was die Marke in URL, Titel oder Beschreibung wirklich nennt.
        felder_namen = ("url",) if nachweis == "url" else ("url", "title", "description")
        bestaetigt, verworfen = [], []
        for p in posten:
            felder = " ".join(str(p.get(f) or "") for f in felder_namen)
            (bestaetigt if _nennt_marke(felder, marke) else verworfen).append(p.get("url"))
        # se_results_count ist Googles Schaetzung der Gesamttreffer; die
        # tatsaechlich gelieferten und geprueften URLs sind der belastbare Teil.
        return {
            "begriff": begriff,
            "treffer": len(bestaetigt),
            "treffer_geschaetzt_google": ergebnis[0].get("se_results_count"),
            "urls": bestaetigt[:5],
            "verworfen": len(verworfen),
            "verworfen_beispiele": verworfen[:2],
        }


# ------------------------------------------------------------ Einzelprüfungen

def _host(url: str) -> str:
    """Hostname ohne `www.` — für den Abgleich einer Website-Angabe."""
    try:
        netz = urllib.parse.urlsplit(url if "//" in url else "//" + url).netloc.lower()
    except ValueError:
        return ""
    return netz[4:] if netz.startswith("www.") else netz


def _domain_bestaetigt(eintrag_id: str, domain: str) -> bool | None:
    """Gehört der Wikidata-Eintrag wirklich zum Auftraggeber?

    Geprüft über P856 (offizielle Website). Rückgabe:
      True  — Website-Angabe passt zur Domain
      False — Website-Angabe vorhanden, zeigt aber woanders hin (fremde Entität)
      None  — keine Website-Angabe im Eintrag, also nicht entscheidbar
    """
    daten = _hole_json("https://www.wikidata.org/w/api.php?action=wbgetentities&ids="
                       f"{urllib.parse.quote(eintrag_id)}&props=claims&format=json")
    if daten is None:
        return None
    ansprueche = (((daten.get("entities") or {}).get(eintrag_id) or {})
                  .get("claims") or {}).get("P856") or []
    seiten = []
    for anspruch in ansprueche:
        wert = ((anspruch.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if isinstance(wert, str):
            seiten.append(_host(wert))
    if not seiten:
        return None
    ziel = _host(domain)
    return any(s == ziel or s.endswith("." + ziel) or ziel.endswith("." + s) for s in seiten)


def _artikel_nennt_domain(sprache: str, titel: str, domain: str) -> bool | None:
    """Verlinkt der Wikipedia-Artikel die Domain? (Zuordnungsnachweis)"""
    daten = _hole_json(
        f"https://{sprache}.wikipedia.org/w/api.php?action=query&prop=extlinks"
        f"&titles={urllib.parse.quote(titel)}&ellimit=500&format=json")
    if daten is None:
        return None
    seiten = ((daten.get("query") or {}).get("pages") or {}).values()
    ziel = _host(domain)
    gefunden_links = False
    for seite in seiten:
        for link in seite.get("extlinks") or []:
            gefunden_links = True
            wert = link.get("*") if isinstance(link, dict) else str(link)
            h = _host(wert or "")
            if h == ziel or h.endswith("." + ziel):
                return True
    return False if gefunden_links else None


def pruefe_wikipedia(marke: str, domain: str | None = None,
                     sprachen=("de", "en")) -> dict:
    """Wikipedia-Artikel und Wikidata-Eintrag prüfen — exakt UND zugeordnet.

    Zwei Fehler des Upstream sind hier behoben:

    1. Er prüfte `marke.lower() in titel.lower()` gegen den ERSTEN Suchtreffer
       der englischen Wikipedia. Ein rein deutschsprachiger Artikel wurde nie
       gefunden.
    2. Namensgleichheit galt als Nachweis. Gemessen am 11.08.2026: die Marke
       „Delta" erhielt volle 30 Punkte wegen des Artikels über Flussdeltas.

    Ist eine `domain` bekannt, wird die Zuordnung deshalb belegt — über P856
    (offizielle Website) bzw. über die Weblinks des Artikels. Ein namensgleicher
    Eintrag ohne diesen Nachweis wird ausgewiesen, aber **nicht** gewertet.
    """
    ergebnis = {
        "plattform": "Wikipedia / Wikidata",
        "geprueft": True,
        "gefunden": False,
        "belege": [],
        "punkte": 0,
        "punkte_max": BUDGET["wikipedia"],
        "artikel": {},
        "wikidata": None,
        "namensgleich_ohne_nachweis": [],
        "methode": "MediaWiki-API (de+en) mit exaktem Titelabgleich, Wikidata "
                   "wbsearchentities mit Label-/Alias-Abgleich; Zuordnung über "
                   "P856 bzw. Artikel-Weblinks" + ("" if domain else
                   " — ohne Domain nicht belegbar, Treffer gelten als unbestätigt"),
    }
    ziel = _normalisiere(marke)
    erreichbar = False

    for sprache in sprachen:
        url = (f"https://{sprache}.wikipedia.org/w/api.php?action=query&list=search"
               f"&srsearch={urllib.parse.quote_plus(marke)}&srlimit=10&format=json")
        daten = _hole_json(url)
        if daten is None:
            ergebnis["artikel"][sprache] = None  # nicht erreichbar
            continue
        erreichbar = True
        treffer = None
        for eintrag in (daten.get("query", {}).get("search") or []):
            titel = eintrag.get("title", "")
            norm = _normalisiere(titel)
            # Exakt, oder mit Klammerzusatz ("Marke (Unternehmen)").
            if norm == ziel or norm.startswith(ziel + " "):
                if domain:
                    zugeordnet = _artikel_nennt_domain(sprache, titel, domain)
                    if zugeordnet is not True:
                        ergebnis["namensgleich_ohne_nachweis"].append(
                            f"{sprache}.wikipedia.org/wiki/{titel}")
                        continue
                treffer = titel
                break
        ergebnis["artikel"][sprache] = treffer
        if treffer:
            ergebnis["gefunden"] = True
            ergebnis["belege"].append(
                f"https://{sprache}.wikipedia.org/wiki/{urllib.parse.quote(treffer.replace(' ', '_'))}"
            )

    if any(ergebnis["artikel"].get(s) for s in sprachen):
        ergebnis["punkte"] += 18

    wd = _hole_json(
        "https://www.wikidata.org/w/api.php?action=wbsearchentities&search="
        f"{urllib.parse.quote_plus(marke)}&language=de&uselang=de&limit=10&format=json"
    )
    if wd is not None:
        erreichbar = True
        for eintrag in (wd.get("search") or []):
            label = eintrag.get("label", "")
            treffer_text = (eintrag.get("match") or {}).get("text", "")
            if not (_normalisiere(label) == ziel or _normalisiere(treffer_text) == ziel):
                continue
            eintrag_id = eintrag.get("id", "")
            bestaetigt = _domain_bestaetigt(eintrag_id, domain) if domain else None
            if domain and bestaetigt is not True:
                # Fremde oder nicht zuordenbare Entität — nennen, nicht werten.
                ergebnis["namensgleich_ohne_nachweis"].append(
                    f"wikidata.org/wiki/{eintrag_id}")
                continue
            ergebnis["wikidata"] = {
                "id": eintrag_id,
                "label": label,
                "beschreibung": eintrag.get("description"),
                "ueber_domain_bestaetigt": bestaetigt,
            }
            ergebnis["belege"].append(f"https://www.wikidata.org/wiki/{eintrag_id}")
            ergebnis["punkte"] += 12
            ergebnis["gefunden"] = True
            break

    if ergebnis["namensgleich_ohne_nachweis"]:
        # Bei generischen Namen werden das schnell 20+ Lemmata — gekürzt, sonst
        # erschlägt die Liste den Bericht.
        anzahl = len(ergebnis["namensgleich_ohne_nachweis"])
        ergebnis["namensgleich_ohne_nachweis"] = ergebnis["namensgleich_ohne_nachweis"][:5]
        ergebnis["namensgleich_ohne_nachweis_anzahl"] = anzahl
        ergebnis["hinweis"] = (
            "Namensgleiche Einträge gefunden, aber nicht dem Auftraggeber zuzuordnen "
            "(keine passende Website-Angabe). Nicht gewertet — Namensgleichheit ist "
            "kein Nachweis."
        )

    if not erreichbar:
        return _leer("Wikipedia / Wikidata", "Wikipedia- und Wikidata-API nicht erreichbar",
                     "wikipedia")

    ergebnis["empfehlungen"] = [
        "Wikidata-Eintrag anlegen bzw. vervollständigen — niedrigere Hürde als ein Artikel",
        "sameAs im Schema auf Wikipedia/Wikidata zeigen lassen",
        "Für einen Artikel gilt Relevanzkriterium: unabhängige Berichterstattung zuerst",
    ]
    return ergebnis


def pruefe_reddit(marke: str, creds: dict, serp: SerpZaehler | None) -> dict:
    """Reddit über die offizielle API prüfen, sonst über den Suchindex."""
    kennung, geheim = creds.get("REDDIT_CLIENT_ID"), creds.get("REDDIT_CLIENT_SECRET")
    if kennung and geheim:
        token = base64.b64encode(f"{kennung}:{geheim}".encode()).decode()
        auth = _hole_json(
            "https://www.reddit.com/api/v1/access_token",
            {"Authorization": f"Basic {token}",
             "Content-Type": "application/x-www-form-urlencoded"},
            daten=b"grant_type=client_credentials",
        )
        zugriff = (auth or {}).get("access_token")
        if zugriff:
            suche = _hole_json(
                "https://oauth.reddit.com/search?limit=25&type=link&q="
                + urllib.parse.quote_plus(f'"{marke}"'),
                {"Authorization": f"Bearer {zugriff}"},
            )
            if suche is not None:
                kinder = (suche.get("data") or {}).get("children") or []
                urls = ["https://www.reddit.com" + (k.get("data") or {}).get("permalink", "")
                        for k in kinder if (k.get("data") or {}).get("permalink")]
                return _bewerte_menge("Reddit", "reddit", len(urls), urls[:5],
                                      "offizielle Reddit-API (OAuth), Suche nach der Marke")

    if serp:
        zaehlung = serp.zaehle("reddit.com", marke)
        if zaehlung is not None:
            return _bewerte_menge("Reddit", "reddit", zaehlung["treffer"], zaehlung["urls"],
                                  f"Google-Abfrage `{zaehlung['begriff']}` (Reddit-API-Zugang fehlt)")

    return _leer("Reddit", "Kein Reddit-API-Zugang (REDDIT_CLIENT_ID/SECRET) und keine "
                           "DataForSEO-Zugangsdaten für die Ersatzabfrage", "reddit")


def pruefe_youtube(marke: str, creds: dict, serp: SerpZaehler | None) -> dict:
    """YouTube über die Data API prüfen, sonst über den Suchindex."""
    key = creds.get("YOUTUBE_API_KEY")
    if key:
        basis = "https://www.googleapis.com/youtube/v3/search"
        frage = urllib.parse.quote_plus(marke)
        kanaele = _hole_json(f"{basis}?part=snippet&type=channel&maxResults=5&q={frage}&key={key}")
        videos = _hole_json(f"{basis}?part=snippet&type=video&maxResults=10&q={frage}&key={key}")
        if kanaele is not None or videos is not None:
            eigener_kanal = None
            belege: list[str] = []
            punkte = 0
            ziel = _normalisiere(marke)
            if kanaele is not None:
                for p in kanaele.get("items", []):
                    titel = (p.get("snippet") or {}).get("title", "")
                    if _normalisiere(titel) == ziel:
                        eigener_kanal = titel
                        kid = (p.get("id") or {}).get("channelId")
                        if kid:
                            belege.append(f"https://www.youtube.com/channel/{kid}")
                        break
                eigener_kanal = eigener_kanal if eigener_kanal else False
                punkte += 9 if eigener_kanal else 0
            anzahl_videos = None
            if videos is not None:
                posten = videos.get("items", [])
                anzahl_videos = len(posten)
                for p in posten[:3]:
                    vid = (p.get("id") or {}).get("videoId")
                    if vid:
                        belege.append(f"https://www.youtube.com/watch?v={vid}")
                punkte += 6 if anzahl_videos else 0
            return {
                "plattform": "YouTube",
                "geprueft": True,
                "gefunden": bool(eigener_kanal) or bool(anzahl_videos),
                "eigener_kanal": eigener_kanal,
                "videos_mit_nennung": anzahl_videos,
                "belege": belege[:5],
                "punkte": punkte,
                "punkte_max": BUDGET["youtube"],
                "methode": "YouTube Data API v3 (Kanal- und Videosuche), "
                           "Kanaltreffer nur bei exaktem Namensabgleich",
            }

    if serp:
        zaehlung = serp.zaehle("youtube.com", marke)
        if zaehlung is not None:
            return _bewerte_menge("YouTube", "youtube", zaehlung["treffer"], zaehlung["urls"],
                                  f"Google-Abfrage `{zaehlung['begriff']}` (kein YOUTUBE_API_KEY)")

    return _leer("YouTube", "Kein YOUTUBE_API_KEY und keine DataForSEO-Zugangsdaten für "
                            "die Ersatzabfrage", "youtube")


def pruefe_linkedin(marke: str, serp: SerpZaehler | None) -> dict:
    """LinkedIn ausschließlich über den Suchindex.

    LinkedIn hat keine öffentliche Such-API, und das Auslesen der Seiten ist
    nach deren Nutzungsbedingungen untersagt. Gezählt wird deshalb, was Google
    von LinkedIn im Index hat.
    """
    if not serp:
        return _leer("LinkedIn", "Keine DataForSEO-Zugangsdaten — LinkedIn ist nur über "
                                 "den Suchindex prüfbar (keine öffentliche API)", "linkedin")
    zaehlung = serp.zaehle("linkedin.com/company", marke, nachweis="url")
    if zaehlung is None:
        return _leer("LinkedIn", "SERP-Abfrage fehlgeschlagen", "linkedin")
    gefunden = zaehlung["treffer"] > 0
    return {
        "plattform": "LinkedIn",
        "geprueft": True,
        "gefunden": gefunden,
        "unternehmensseite_im_index": gefunden,
        "belege": zaehlung["urls"],
        "punkte": BUDGET["linkedin"] if gefunden else 0,
        "punkte_max": BUDGET["linkedin"],
        "methode": f"Google-Abfrage `{zaehlung['begriff']}` — keine öffentliche LinkedIn-API",
    }


def pruefe_branchenquellen(marke: str, serp: SerpZaehler | None) -> dict:
    """Bewertungs- und Branchenportale über den Suchindex, 5 Punkte je Fundstelle."""
    if not serp:
        return _leer("Branchen- und Bewertungsquellen",
                     "Keine DataForSEO-Zugangsdaten", "branchenquellen")
    seiten: dict[str, dict] = {}
    belege: list[str] = []
    punkte = 0
    fehlversuche = 0
    for name, domain in BRANCHEN_SEITEN:
        zaehlung = serp.zaehle(domain, marke, nachweis="url")
        if zaehlung is None:
            seiten[name] = {"geprueft": False, "gefunden": None}
            fehlversuche += 1
            continue
        gefunden = zaehlung["treffer"] > 0
        seiten[name] = {"geprueft": True, "gefunden": gefunden, "urls": zaehlung["urls"]}
        if gefunden:
            punkte += 5
            belege.extend(zaehlung["urls"][:1])
    if fehlversuche == len(BRANCHEN_SEITEN):
        return _leer("Branchen- und Bewertungsquellen", "Alle SERP-Abfragen fehlgeschlagen",
                     "branchenquellen")
    return {
        "plattform": "Branchen- und Bewertungsquellen",
        "geprueft": True,
        "gefunden": punkte > 0,
        "seiten": seiten,
        "belege": belege[:5],
        "punkte": min(punkte, BUDGET["branchenquellen"]),
        "punkte_max": BUDGET["branchenquellen"],
        "methode": "Google-`site:`-Abfragen je Portal, 5 Punkte je Fundstelle",
    }


def pruefe_zusatz(marke: str) -> dict:
    """Freie Zusatzquellen — erfasst, aber NICHT bewertet.

    GitHub, Stack Exchange und OpenStreetMap sind je Branche unterschiedlich
    aussagekräftig. Ein Sanitärbetrieb ohne GitHub-Konto ist nicht schlechter
    sichtbar; eine Bewertung wäre Willkür. Sie stehen als Befund im Bericht.
    """
    aus: dict[str, dict] = {}

    gh = _hole_json("https://api.github.com/search/repositories?per_page=5&q="
                    + urllib.parse.quote_plus(marke),
                    {"Accept": "application/vnd.github+json"})
    aus["GitHub"] = ({"geprueft": True, "treffer": gh.get("total_count", 0),
                      "urls": [p.get("html_url") for p in (gh.get("items") or [])[:3]]}
                     if gh is not None else {"geprueft": False, "treffer": None})

    se = _hole_json("https://api.stackexchange.com/2.3/search/excerpts?site=stackoverflow"
                    "&pagesize=5&q=" + urllib.parse.quote_plus(marke))
    aus["Stack Overflow"] = ({"geprueft": True, "treffer": len(se.get("items") or [])}
                             if se is not None else {"geprueft": False, "treffer": None})

    # Nominatim: 1 Anfrage/Sekunde und echter User-Agent sind Pflicht.
    time.sleep(1)
    osm = _hole_json("https://nominatim.openstreetmap.org/search?format=json&limit=5&q="
                     + urllib.parse.quote_plus(marke))
    aus["OpenStreetMap"] = ({"geprueft": True, "treffer": len(osm or []),
                             "namen": [e.get("display_name") for e in (osm or [])[:3]]}
                            if osm is not None else {"geprueft": False, "treffer": None})

    return {
        "hinweis": "Erfasst, aber nicht in den Score eingerechnet — die Relevanz "
                   "dieser Quellen hängt an der Branche.",
        "quellen": aus,
    }


def _bewerte_menge(plattform: str, budget_key: str, treffer: int, urls: list,
                   methode: str) -> dict:
    """Punkte nach Fundmenge staffeln (Reddit/YouTube über den Suchindex)."""
    budget = BUDGET[budget_key]
    if treffer == 0:
        punkte = 0
    elif treffer < 5:
        punkte = round(budget * 0.5)
    elif treffer < 20:
        punkte = round(budget * 0.75)
    else:
        punkte = budget
    return {
        "plattform": plattform,
        "geprueft": True,
        "gefunden": treffer > 0,
        "fundstellen": treffer,
        "belege": urls,
        "punkte": punkte,
        "punkte_max": budget,
        "methode": methode,
        "hinweis": "Fundstellen sind die von der Suche gelieferten Treffer, "
                   "keine vollständige Zählung.",
    }


# ----------------------------------------------------------------- Auswertung

def berechne_score(plattformen: dict) -> dict:
    """Score über die **geprüften** Plattformen, Rest renormiert.

    Ohne Renormierung würde ein fehlender Zugang wie ein fehlendes Profil
    wirken — das war der Kernfehler der alten Fassung.
    """
    erreicht = 0
    moeglich = 0
    geprueft: list[str] = []
    offen: list[str] = []
    for key, eintrag in plattformen.items():
        budget = BUDGET.get(key)
        if not budget:
            continue
        if eintrag.get("geprueft") and isinstance(eintrag.get("punkte"), int):
            erreicht += eintrag["punkte"]
            moeglich += budget
            geprueft.append(key)
        else:
            offen.append(key)
    score = round(100 * erreicht / moeglich) if moeglich else None
    return {
        "score": score,
        "punkte_erreicht": erreicht,
        "punkte_pruefbar": moeglich,
        "anteil_geprueft_prozent": round(100 * moeglich / sum(BUDGET.values())),
        "geprueft": geprueft,
        "nicht_geprueft": offen,
        "rechenweg": (
            f"{erreicht} von {moeglich} prüfbaren Punkten = {score}/100. "
            f"Nicht geprüfte Plattformen ({', '.join(offen) or 'keine'}) sind aus "
            "Zähler und Nenner herausgerechnet und gehen NICHT als Mangel ein."
            if moeglich else
            "Keine Plattform konnte geprüft werden — kein Score. Zugangsdaten fehlen."
        ),
    }


def generate_brand_report(brand_name: str, domain: str | None = None,
                          location_code: int = 2276, language_code: str = "de") -> dict:
    """Vollständiger Markensichtbarkeits-Bericht."""
    creds = zugangsdaten()
    serp = None
    if creds.get("DATAFORSEO_LOGIN") and creds.get("DATAFORSEO_PASSWORD"):
        serp = SerpZaehler(creds["DATAFORSEO_LOGIN"], creds["DATAFORSEO_PASSWORD"],
                           location_code, language_code)

    plattformen = {
        "wikipedia": pruefe_wikipedia(brand_name, domain),
        "branchenquellen": pruefe_branchenquellen(brand_name, serp),
        "reddit": pruefe_reddit(brand_name, creds, serp),
        "youtube": pruefe_youtube(brand_name, creds, serp),
        "linkedin": pruefe_linkedin(brand_name, serp),
    }

    bericht = {
        "marke": brand_name,
        "domain": domain,
        "markt": {"location_code": location_code, "language_code": language_code},
        "bewertung": berechne_score(plattformen),
        "plattformen": plattformen,
        "zusatzquellen": pruefe_zusatz(brand_name),
        "zugaenge": {
            "dataforseo": bool(serp),
            "youtube_api": bool(creds.get("YOUTUBE_API_KEY")),
            "reddit_api": bool(creds.get("REDDIT_CLIENT_ID") and creds.get("REDDIT_CLIENT_SECRET")),
        },
        "grenzen": [
            "Momentaufnahme. Plattformen und Suchindex ändern sich laufend.",
            "Fundstellen über die Google-Suche sind Indexstände, keine vollständige "
            "Zählung der Plattform selbst.",
            "LinkedIn, Trustpilot und G2 werden über den Suchindex erfasst — deren "
            "Nutzungsbedingungen untersagen das direkte Auslesen.",
            "Keine Aussage über Tonalität oder Aktualität der Nennungen.",
            "„nicht geprüft\" heißt nicht „nicht vorhanden\".",
        ],
    }
    if serp:
        bericht["kosten"] = {
            "serp_abfragen": serp.abfragen,
            "geschaetzt_usd": serp.kosten,
            "hinweis": "Schätzung mit dem Preis je Live-Abfrage, Stand 11.08.2026.",
        }
    return bericht


def main() -> int:
    p = argparse.ArgumentParser(
        description="Prüft die Sichtbarkeit einer Marke auf KI-relevanten Plattformen.")
    p.add_argument("marke", help="Markenname, z. B. \"nonlest\"")
    p.add_argument("domain", nargs="?", help="Domain (optional, nur zur Ausgabe)")
    p.add_argument("--location-code", type=int, default=2276, help="DataForSEO-Markt (2276 = DE)")
    p.add_argument("--language-code", default="de")
    p.add_argument("--out", help="JSON-Datei (Standard: stdout)")
    args = p.parse_args()

    bericht = generate_brand_report(args.marke, args.domain,
                                   args.location_code, args.language_code)
    text = json.dumps(bericht, indent=2, ensure_ascii=False, default=str)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        b = bericht["bewertung"]
        print(f"[ok] {args.out} — Score {b['score']}/100 "
              f"({b['anteil_geprueft_prozent']} % der Signale geprüft)", file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
