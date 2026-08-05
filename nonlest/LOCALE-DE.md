# nonlest — Ausgabe-Sprache & Branding (verbindlich)

> **Diese Datei überschreibt die englischen Vorlagen/Header/Begriffe in den Upstream-SKILL.md.**
> Vor jeder kundengerichteten Ausgabe (Reports, Zusammenfassungen, PDF-Quelltexte) lesen und befolgen.
> Interne Zwischendateien dürfen englisch bleiben — **die Kunden-Deliverables sind Deutsch.**

## 1. Sprache & Ton

- **Sprache: Deutsch.** Durchgängig, inklusive Überschriften, Tabellen-Header, Findings, Empfehlungen.
- **Ansprache: „ihr/euch"** (nicht „Sie", nicht „du"). Beispiel: „Eure Website liefert kein Schema."
- **Ton: sachlich, ehrlich, ohne Agentur-Marketing.** Keine Superlative („revolutionär", „das Beste"). Wenn sich eine Maßnahme oder die Analyse selbst nicht lohnt, **sagt das offen** — das ist bewusstes nonlest-Framing, kein Verkaufsgespräch.
- **Fachbegriffe** (Schema, Crawler, llms.txt, E-E-A-T, Citability) bleiben stehen, aber einmal kurz auf Deutsch erklärt.
- **Keine unbelegten Claims.** Zahlen/Studien nur nennen, wenn belegbar. Live-Zitier-Quote je KI-System wird aktuell **nicht** gemessen → nicht behaupten. Google AI Overviews sind per API nicht abrufbar → nicht als messbar darstellen.

## 2. Kanonischer Report-Header (ersetzt den englischen Header-Block)

`GEO-AUDIT-REPORT.md` **muss** exakt so beginnen (der PDF-Generator liest diese Felder fürs Cover):

```markdown
# GEO-Analyse: [Firmenname]

**Domain:** [domain.de]
**Analyse-Datum:** [z. B. 22. Juli 2026]
**Branche:** [erkannte Branche]
**Standort:** [Ort, sonst „—"]
**Plattform:** [CMS/Tech, z. B. WordPress + Yoast, sonst „—"]

## Gesamt-GEO-Score: [X] / 100 ([Bewertung])

> [2-3 Sätze: GEO-Gesundheit, größte Stärke, kritischste Lücke.]
```

Danach folgen die Sektionen (Reihenfolge beibehalten, nur übersetzt):
`## Einzelbewertung der Komponenten` (Score-Tabelle) · `## Kritische Punkte` · `## Was bereits gut ist` · `## 90-Tage-Fahrplan` · `## Generiertes Schema` · Detail-Sektionen.

## 2a. Detail-Sektion je Komponente — Pflicht im Vollreport

Für **jede** der sechs Komponenten folgt eine eigene Sektion
`## Detail: <Komponente> (<Score>/100)`. Sie ist der eigentliche Gegenwert des
Reports und muss drei Dinge enthalten:

1. **Betroffene Seiten — konkret.** Tabelle mit echten URLs der geprüften Website,
   je Zeile **Befund → Maßnahme**. Keine allgemeinen Ratschläge ohne Seitenbezug.
2. **Beispiel-Formulierung.** Der aktuelle Stand („Aktuell") und ein konkreter
   Textvorschlag („Vorschlag") zum Übernehmen. **Kein Vorher/Nachher mit
   behaupteter Wirkung** — die Maßnahme ist prüfbar, die Wirkung wäre es nicht.
3. **Vorlage zum Kopieren.** Wo es passt, ein fertiger JSON-LD-Block oder
   Textbaustein, der direkt übernommen werden kann.

Das gekürzte Beispiel-PDF für die Website enthält diese Sektionen bewusst nicht —
im ausgelieferten Report sind sie Pflicht.

## 3. Bewertungs-Labels (statt Excellent/Good/…)

| Score | Label |
|---|---|
| 85–100 | Sehr gut |
| 70–84 | Gut |
| 55–69 | Durchschnitt |
| 40–54 | Ausbaufähig |
| 0–39 | Kritisch |

## 4. Severity-Begriffe (wichtig fürs PDF-Styling)

Finding-Überschriften (`###`) müssen mit einem dieser Wörter beginnen, damit der PDF-Generator sie farbig markiert:
**Kritisch** (rot) · **Hoch** (orange) · **Mittel** (gelb) · **Niedrig** (grün).

Beispiel: `### 1. Kritisch: Kein Organization-Schema vorhanden`

## 5. Branche-Übersetzung (Business-Type-Detection)

SaaS → „SaaS/Software" · Local Service → „Lokaler Dienstleister" · E-commerce → „Onlineshop" · Publisher → „Publisher/Redaktion" · Agency → „Agentur" · Other → „Sonstige".
