---
name: geo-report-pdf
description: Generate a professional PDF report from a GEO audit using pandoc + Chrome headless. Converts GEO-AUDIT-REPORT.md into a styled, client-ready PDF with a cover page, color-coded score tables, severity-tagged findings, and a 90-day roadmap.
version: 2.1.0
author: geo-seo-claude (nonlest fork)
tags: [geo, pdf, report, client-deliverable, professional]
allowed-tools: Read, Grep, Glob, Bash, Write
---

# GEO PDF Report Generator (pandoc pipeline) — nonlest fork

Cross-platform (Windows / macOS / Linux). Branded for **nonlest**, output **German**.

## Prerequisites

- **pandoc** — https://pandoc.org/installing.html (`winget install JohnMacFarlane.Pandoc` on Windows, `brew install pandoc` on macOS)
- **Google Chrome** — any standard install

No Python dependencies. No ReportLab. No JSON data wrangling.

## How It Works

1. Read `GEO-AUDIT-REPORT.md` in the current directory (created by `/geo audit`)
2. Extract cover metadata from the report (brand name, domain, GEO score, date, locations)
3. Run `pandoc` with the bundled CSS + HTML template to produce a self-contained `GEO-REPORT.html`
4. Run Chrome headless to print the HTML to `GEO-REPORT.pdf`

The pandoc template (`~/.claude/skills/geo/templates/geo-report-template.html`) injects:
- A dark nonlest cover section with logo lockup and the GEO score badge (green)
- Per-section cover metadata (date, business type, locations, platform)
- JavaScript that runs inside Chrome before printing to color-code score cells and severity-tag finding sections

Fonts (Geist) and the logo live in `~/.claude/skills/geo/templates/` and are embedded offline via `--embed-resources` + `--resource-path`.

## Workflow

### Step 0: Locate pandoc and Chrome (cross-platform)

Run this detection block first. It sets `$PANDOC` and `$CHROME` for the later steps.

```bash
TPL="$HOME/.claude/skills/geo/templates"

# --- pandoc ---
if command -v pandoc >/dev/null 2>&1; then
  PANDOC="pandoc"
else
  PANDOC=$(find "$HOME/AppData/Local/Microsoft/WinGet/Packages" -name pandoc.exe 2>/dev/null | head -1)
fi
[ -z "$PANDOC" ] && { echo "pandoc not found — install it (see Prerequisites)"; exit 1; }

# --- Chrome ---
for c in \
  "/c/Program Files/Google/Chrome/Application/chrome.exe" \
  "/c/Program Files (x86)/Google/Chrome/Application/chrome.exe" \
  "$HOME/AppData/Local/Google/Chrome/Application/chrome.exe" \
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  "$(command -v google-chrome 2>/dev/null)" \
  "$(command -v chromium 2>/dev/null)"; do
  [ -x "$c" ] && CHROME="$c" && break
done
[ -z "$CHROME" ] && { echo "Chrome not found — install Google Chrome"; exit 1; }

echo "pandoc: $PANDOC"
echo "chrome: $CHROME"
```

### Step 1: Check for audit report

Look for `GEO-AUDIT-REPORT.md` in the current directory. If absent, tell the user to run `/geo audit <url>` first.

### Step 2: Extract cover metadata from the report

Read the top of `GEO-AUDIT-REPORT.md` and extract the fields below. The report is German; accept both German and English labels for robustness.

| Field | Where to find it (DE / EN) |
|---|---|
| `brand_name` | First H1 title (after "GEO-Analyse:" / "GEO Audit Report:") |
| `domain` | `**Domain:**` line |
| `geo_score` | `## Gesamt-GEO-Score: XX / 100` / `## Overall GEO Score: XX / 100` |
| `score_label` | Word after the score on that same line (e.g. "Ausbaufähig", "Gut") |
| `date` | `**Analyse-Datum:**` / `**Audit Date:**` line |
| `business_type` | `**Branche:**` / `**Business Type:**` line |
| `locations` | `**Standort:**` / `**Locations:**` line |
| `platform` | `**Plattform:**` / `**CMS:**` line |

### Step 3: Run pandoc

`--resource-path` points at the templates dir so the Geist fonts and logo referenced by the CSS/HTML get embedded offline.

```bash
"$PANDOC" GEO-AUDIT-REPORT.md \
  --to html5 \
  --standalone \
  --embed-resources \
  --resource-path "$TPL" \
  --template "$TPL/geo-report-template.html" \
  --css "$TPL/geo-report-style.css" \
  --metadata title="GEO-Analyse — <brand_name>" \
  --metadata brand_name="<brand_name>" \
  --metadata domain="<domain>" \
  --metadata geo_score="<geo_score>" \
  --metadata score_label="<score_label>" \
  --metadata date="<date>" \
  --metadata business_type="<business_type>" \
  --metadata locations="<locations>" \
  --metadata platform="<platform>" \
  -o GEO-REPORT.html
```

Replace `<field>` placeholders with values extracted in Step 2. If a field is not found in the report, omit that `--metadata` flag — the template has sensible German defaults.

### Step 4: Run Chrome headless

Chrome is a native app; on Windows/Git Bash it needs a Windows-style `file:///C:/...` URL, not the MSYS `/c/...` path. Convert with `cygpath` when present.

```bash
HTML_URL="file://$(pwd)/GEO-REPORT.html"
PDF_OUT="$(pwd)/GEO-REPORT.pdf"
if command -v cygpath >/dev/null 2>&1; then
  HTML_URL="file:///$(cygpath -m "$(pwd)/GEO-REPORT.html")"
  PDF_OUT="$(cygpath -m "$(pwd)/GEO-REPORT.pdf")"
fi

"$CHROME" \
  --headless=new \
  --disable-gpu \
  --no-sandbox \
  --print-to-pdf="$PDF_OUT" \
  --print-to-pdf-no-header \
  --no-pdf-header-footer \
  --virtual-time-budget=5000 \
  "$HTML_URL"
```

### Step 5: Report completion

Tell the user:
- `GEO-REPORT.pdf` was generated in the current directory
- File size
- On Windows: `start GEO-REPORT.pdf` to preview it (macOS: `open GEO-REPORT.pdf`)

## What the PDF Contains

- **Cover page** — nonlest dark cover, logo lockup, brand name, domain, GEO score badge (green, colored by score), analysis date, business type, location, platform
- **Score tables** — Cells containing `XX/100` are color-coded: ≥80 green, ≥65 teal, ≥50 amber, ≥35 orange, <35 red
- **Finding sections** — `h3` headings containing "Kritisch/Hoch/Mittel/Niedrig" (or Critical/High/Medium/Low) get severity-colored left-border callout blocks
- **Section page breaks** — Major sections break to new pages automatically
- **Code blocks** — JSON schema templates render with dark theme monospace styling
- **Page footer** — nonlest · GEO-Analyse · nonlest.de + page numbers (via CSS `@page`)

## Customizing the Report

- **Colors / typography** — Edit `~/.claude/skills/geo/templates/geo-report-style.css` (nonlest tokens in `:root`)
- **Cover layout / logo** — Edit `~/.claude/skills/geo/templates/geo-report-template.html`
- **Score thresholds for color-coding** — Edit the `scoreColor()` function in the template's `<script>` block
- **Which sections get page breaks** — Edit the `breakBefore` array in the template's `<script>` block

## Troubleshooting

| Problem | Fix |
|---|---|
| `pandoc not found` | Install pandoc (see Prerequisites). Detection also scans the WinGet package dir. |
| Chrome not found | Install Google Chrome, or add its path to the detection loop in Step 0 |
| PDF is blank / empty | Increase `--virtual-time-budget` to 8000 |
| Fonts look wrong | Ensure `geo/templates/fonts/*.woff2` exist; `--resource-path` must point at the templates dir |
| Logo missing on cover | Ensure `geo/templates/nonlest-logo.png` exists |
| Cover metadata missing | Check GEO-AUDIT-REPORT.md has the standard German header format |
