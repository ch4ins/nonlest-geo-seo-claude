#!/usr/bin/env python3
"""Netzfreie Tests für den Brand-Scanner.

Ausführen: python scripts/test_brand_scanner.py

Geprüft wird die Logik, an der der Upstream falsche Aussagen produziert hat:
Abwesenheit ohne Prüfung, Namensgleichheit als Nachweis, und ungefilterte
Google-Treffer als Belege.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from brand_scanner import (  # noqa: E402
    BUDGET,
    _leer,
    _nennt_marke,
    berechne_score,
)


def test_nicht_geprueft_behauptet_keine_abwesenheit():
    e = _leer("YouTube", "kein Key", "youtube")
    assert e["geprueft"] is False
    # Entscheidend: NICHT False. False hiesse "es gibt keinen Kanal".
    assert e["gefunden"] is None
    assert e["punkte"] is None


def test_score_renormiert_auf_geprueftes():
    """Fehlender Zugang darf nicht wie ein fehlendes Profil wirken."""
    plattformen = {
        "wikipedia": {"geprueft": True, "punkte": 30},
        "branchenquellen": _leer("x", "kein Zugang", "branchenquellen"),
        "reddit": _leer("x", "kein Zugang", "reddit"),
        "youtube": _leer("x", "kein Zugang", "youtube"),
        "linkedin": _leer("x", "kein Zugang", "linkedin"),
    }
    b = berechne_score(plattformen)
    # 30 von 30 pruefbaren Punkten = 100, nicht 30 von 100.
    assert b["punkte_pruefbar"] == 30
    assert b["score"] == 100
    assert b["anteil_geprueft_prozent"] == 30
    assert set(b["nicht_geprueft"]) == {"branchenquellen", "reddit", "youtube", "linkedin"}


def test_score_ohne_jede_pruefung_ist_kein_null_sondern_none():
    plattformen = {k: _leer("x", "kein Zugang", k) for k in BUDGET}
    b = berechne_score(plattformen)
    assert b["score"] is None, "ohne Prüfung darf kein Score erscheinen"
    assert "Zugangsdaten fehlen" in b["rechenweg"]


def test_score_zaehlt_erreichte_punkte():
    plattformen = {
        "wikipedia": {"geprueft": True, "punkte": 12},
        "linkedin": {"geprueft": True, "punkte": 10},
    }
    b = berechne_score(plattformen)
    assert (b["punkte_erreicht"], b["punkte_pruefbar"]) == (22, 40)
    assert b["score"] == 55


def test_markenfilter_verwirft_fremde_treffer():
    """Gemessene Fehltreffer aus echten Google-Antworten (11.08.2026)."""
    echt = [
        "https://www.sortlist.de/agency/nonlest",
        "https://clutch.co/profile/nonlest",
        "https://de.linkedin.com/company/nonlest",
        "Agentur nonlest aus Bremen",
    ]
    fremd = [
        "https://de.linkedin.com/company/unevagmbh",
        "https://www.reddit.com/r/datenschutz/comments/1qaym30/anonymisiertes_tracking_mit_umami/",
        "https://www.sortlist.de/s/unternehmenskommunikation/bremen-hb-de",
    ]
    for t in echt:
        assert _nennt_marke(t, "nonlest"), t
    for t in fremd:
        assert not _nennt_marke(t, "nonlest"), t


def test_markenfilter_zaehlt_kein_teilwort():
    assert not _nennt_marke("https://example.com/nonlestings", "nonlest")
    assert not _nennt_marke("praenonlest", "nonlest")


def test_markenfilter_ist_schreibweisentolerant():
    assert _nennt_marke("Nonlest GmbH", "nonlest")
    assert _nennt_marke("https://x.de/agency/NONLEST/", "nonlest")
    assert _nennt_marke("Müller Sanitär", "müller sanitär")
    # Umlaut normalisiert auf beiden Seiten
    assert _nennt_marke("Mueller? nein: Müller", "Müller")


def test_leere_marke_matcht_nichts():
    assert not _nennt_marke("irgendwas", "")


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fehler = 0
    for t in tests:
        try:
            t()
            print(f"  PASS {t.__name__}")
        except AssertionError as e:
            fehler += 1
            print(f"  FAIL {t.__name__}: {e}")
    print(f"\n{len(tests) - fehler} passed, {fehler} failed")
    return 1 if fehler else 0


if __name__ == "__main__":
    raise SystemExit(main())
