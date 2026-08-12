# nonlest GEO-SEO — Claude-Skill (Fork)

Werkzeugkasten für **GEO-Audits**: prüft eine Website darauf, ob KI-Suchsysteme
sie überhaupt lesen, verstehen und als Quelle nennen können. Ergebnis ist ein
GEO-Score (0–100) mit priorisierten Maßnahmen, auf Deutsch, als Markdown und als
gebrandetes PDF.

> **Fork von [zubair-trabzada/geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude)**
> (MIT, Copyright © 2026 Zubair Trabzada — siehe [LICENSE](LICENSE)).
> Upstream bleibt als Remote `upstream` verbunden. Dieser Fork ist **privat** und
> produktiv im Einsatz: `templates/nonlest-logo.png`, die deutschen Report-Texte
> und die Preis-/Leistungslogik sind kundeneigen und gehen **nicht** zurück an
> den Upstream.

---

## Was das Werkzeug leistet — und was nicht

**Es prüft die Voraussetzungen an der Website:**
Crawler-Zugriff (GPTBot, ClaudeBot, PerplexityBot, Google-Extended …),
Zitierfähigkeit der Textblöcke, Struktur, Schema.org, `llms.txt`,
technische Grundlagen, E-E-A-T-Signale, Marken-Erwähnungen.

**Es fragt die KI-Systeme NICHT ab.** Ob ChatGPT oder Perplexity eine Domain
tatsächlich nennen, misst ein anderes Werkzeug:
[`nonlest-geo-analyzer`](https://github.com/ch4ins/nonlest-geo-analyzer)
(Zitier-Analyse, eigene Leistung, eigener Preis). Diese Trennung ist verkauft
und muss erhalten bleiben — wer sie aufweicht, behauptet einen
Leistungsbestandteil, den das Grundprodukt nicht enthält.

**Der Bericht entsteht unter Einsatz eines Sprachmodells.** Bewertung und
Berichtstext sind fachliche Einschätzung, keine Messung. Das muss im Ergebnis
dranstehen (§ 5a UWG).

---

## Installation (dieser Fork)

```bash
git clone git@github.com:ch4ins/nonlest-geo-seo-claude.git
cd nonlest-geo-seo-claude
./install-win.sh    # Windows: aus Git Bash, nicht PowerShell/CMD
./install.sh        # macOS/Linux
```

Die Python-Abhängigkeiten landen in einer eigenen Umgebung unter
`~/.claude/skills/geo/.venv/`; das System-Python bleibt unberührt.

**Voraussetzungen:** Python 3.8+, Claude Code CLI, Git. Für das PDF zusätzlich
**pandoc** und **Chrome/Chromium** (der Skill findet auch WinGet-Installationen,
die nicht im `PATH` stehen).

### Zugangsdaten

Optional, aber der Brand-Scanner bleibt sonst halb blind. Vorlage:
[`.env.example`](.env.example) → `~/.config/geo-seo/.env`.
DataForSEO wird zusätzlich aus `~/.config/seo-agi/.env` gelesen (dort liegt es
schon für das SEO-Briefing).

| Variable | Wofür | Kosten |
|---|---|---|
| `DATAFORSEO_LOGIN` / `_PASSWORD` | Google-`site:`-Abfragen für LinkedIn, Trustpilot, G2, ProvenExpert, Sortlist, Clutch | ~1,8 Cent je Marke |
| `YOUTUBE_API_KEY` | echte YouTube-Prüfung (Data API v3) | kostenlos, ~100 Abfragen/Tag |
| `REDDIT_CLIENT_ID` / `_SECRET` | echte Reddit-Prüfung (OAuth) | kostenlos |

Fehlt ein Zugang, weist der Bericht die Plattform als **„nicht geprüft"** aus und
rechnet ihre Punkte aus Zähler *und* Nenner. Es wird nie eine Abwesenheit
behauptet.

---

## Befehle

| Befehl | Wirkung |
|---|---|
| `/geo audit <url>` | Vollaudit über parallele Subagenten |
| `/geo quick <url>` | Kurzeinschätzung der KI-Sichtbarkeit |
| `/geo citability <url>` | Zitierfähigkeit der Inhalte bewerten |
| `/geo crawlers <url>` | KI-Crawler-Zugriff prüfen (robots.txt) |
| `/geo llmstxt <url>` | `llms.txt` prüfen oder erzeugen |
| `/geo brands <url>` | Marken-Erwähnungen auf KI-relevanten Plattformen |
| `/geo platforms <url>` | Plattformspezifische Optimierung |
| `/geo schema <url>` | Strukturierte Daten analysieren/erzeugen |
| `/geo technical <url>` | Technisches SEO |
| `/geo content <url>` | Inhaltsqualität & E-E-A-T |
| `/geo report <url>` | Kundenfertiger Report (Markdown) |
| `/geo report-pdf` | Gebrandetes PDF |

Der Brand-Scanner läuft auch ohne Claude:

```bash
python scripts/brand_scanner.py "nonlest" nonlest.de --out brand.json
```

---

## Was dieser Fork ändert

**Sprache und Ausgabe.** Berichte auf Deutsch, Ansprache „ihr/euch"; verbindliche
Vorgaben in [`nonlest/LOCALE-DE.md`](nonlest/LOCALE-DE.md). Diese Datei überstimmt
die englischen Vorlagen der Skills — inklusive Score-Bezeichnungen
(55–69 = „Durchschnitt") und der Pflicht-Detailsektion je Komponente
(Befund → Maßnahme, **kein** Vorher/Nachher).

**PDF im nonlest-Layout.** [`templates/`](templates/): Vollflächiges Cover,
Fortschrittsring am Score, Haarlinien statt Schatten, Geist-Fonts eingebettet
(SIL OFL 1.1, Lizenz liegt in
[`templates/fonts/`](templates/fonts/LICENSE-Geist.txt)). Das Template ist
parametrisiert, damit ein zweiter Berichtstyp es mitnutzen kann.

**Windows-tauglich.** `geo-report-pdf` erkennt pandoc und Chrome auch in
WinGet-Paketverzeichnissen und rechnet MSYS-Pfade über `cygpath` um — ohne das
erzeugte Chrome ein PDF mit `ERR_FILE_NOT_FOUND`.

**Brand-Scanner prüft wirklich.** Der Upstream rief nur Wikipedia und Wikidata ab
und gab für YouTube, Reddit, LinkedIn und die Portale `has_channel: False` &
Co. zurück — Werte, die er nie geschrieben hat. Vier von fünf Plattformen,
70 von 100 Punkten, behaupteten eine Abwesenheit, nach der niemand gesehen hatte.
Jetzt: echte Abrufe, Belege je Treffer, Score nur über Geprüftes. Details und die
gemessenen Fehlerfälle in
[`docs/scoring-methodology.md`](docs/scoring-methodology.md).

**Unbelegte Zahlen entfernt.** Der Upstream-README nannte Marktzahlen und
Korrelationen („+527 %", „3× stärker als Backlinks", „0,737") ohne prüfbare
Quelle. Sie stehen hier nicht mehr — nicht aus Prinzipienreiterei, sondern weil
solche Zahlen aus einer README erfahrungsgemäß in Angebote und Produktseiten
wandern. Dort wären sie eine unzulässige Werbeaussage.

---

## Gewichtung des GEO-Scores

| Bereich | Gewicht |
|---|---|
| KI-Zitierfähigkeit & Sichtbarkeit | 25 % |
| Marken-Autorität | 20 % |
| Inhaltsqualität & E-E-A-T | 20 % |
| Technische Grundlagen | 15 % |
| Strukturierte Daten | 10 % |
| Plattform-Optimierung | 10 % |

Ein niedriger Score bei wenig geprüften Signalen heißt **„kaum gemessen"**, nicht
„unsichtbar". Der Bericht weist beides getrennt aus.

---

## Grenzen

- **Google AI Overviews sind per Schnittstelle nicht abrufbar** — sie werden
  weder bewertet noch beworben.
- Marken-Erwähnungen über den Suchindex sind **Indexstände**, keine vollständige
  Zählung der Plattform. LinkedIn, Trustpilot und G2 haben keine nutzbare API;
  abgefragt wird Google, nicht die Plattform — Scraping verstieße gegen deren
  Nutzungsbedingungen.
- Namensgleichheit ist kein Nachweis: Ein gleichnamiger Wikipedia-Artikel zählt
  nur, wenn P856 oder die Artikel-Weblinks auf die Kundendomain zeigen.
- Momentaufnahme. Plattformen, Suchindex und KI-Systeme ändern sich laufend.

---

## Aufbau

```
geo/SKILL.md            Haupt-Skill, Befehlsrouting
skills/                 15 Unter-Skills (Audit, Citability, Crawlers, Schema …)
agents/                 5 parallele Subagenten
scripts/                Python-Werkzeuge
  brand_scanner.py        Marken-Sichtbarkeit (echte Abrufe, mit Tests)
  test_brand_scanner.py   netzfreie Tests der Ehrlichkeitsregeln
  fetch_page.py           HTML/JSON-LD holen, ohne Markdown-Verlust
  citability_scorer.py    Zitierfähigkeit je Textblock
  llmstxt_generator.py    llms.txt prüfen/erzeugen
schema/                 JSON-LD-Vorlagen
templates/              PDF-Layout (nonlest), Fonts, Logo
nonlest/LOCALE-DE.md    verbindliche deutsche Ausgabevorgaben
docs/                   Scoring-Methodik, Architektur, Skill-Übersicht
```

Laufzeitdaten der CRM-Skills liegen in `~/.geo-prospects/` und werden vom
Deinstallierer **nicht** entfernt.

---

## Tests

```bash
python scripts/test_brand_scanner.py    # netzfrei
python -m pytest -q                     # übrige Tests
```

---

## Upstream-Änderungen holen

```bash
git fetch upstream
git log --oneline HEAD..upstream/main
```

`origin` zeigt auf das nonlest-Repo, `upstream` auf das Original — ein Push
landet daher nie versehentlich beim fremden Projekt. Vor einer Übernahme prüfen,
ob sie die deutschen Vorgaben, das PDF-Layout oder den Brand-Scanner
zurückdreht.

---

## Lizenz

MIT. Copyright © 2026 Zubair Trabzada (Upstream) und nonlest (Änderungen dieses
Forks) — vollständiger Text in [LICENSE](LICENSE).
Geist-Fonts: SIL OFL 1.1, Copyright © 2023 Vercel in Zusammenarbeit mit
basement.studio — siehe [`templates/fonts/LICENSE-Geist.txt`](templates/fonts/LICENSE-Geist.txt).
