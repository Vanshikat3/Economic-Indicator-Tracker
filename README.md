# India Macro Tracker

An equity-research macro dashboard: ~44 indicators across inflation, growth,
rates, liquidity, high-frequency activity, external trade, and climate. Modular
scrapers feed a SQLite store; a Streamlit + Plotly frontend reads from it.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# (optional) see it render immediately with demo data
python seed_demo.py
streamlit run app.py

# real data — get a free FRED key first
export FRED_API_KEY=your_key
rm -f data/macro.db          # clear demo data
python -m ingestion.runner   # pulls FRED + yfinance + NOAA SOI
streamlit run app.py
```

## Architecture

```
india-macro-tracker/
├── config/indicators.py     # registry: every indicator declared once
├── ingestion/
│   ├── base.py              # retry/session/transform machinery
│   ├── fred_fetcher.py      # SOURCE 1: REST API
│   ├── soi_fetcher.py       # SOURCE 2: BeautifulSoup scrape (+ fixed-width)
│   ├── rbi_fetcher.py       # SOURCE 3: direct Excel/CSV download
│   ├── yfinance_fetcher.py  # SOURCE 4: markets + derived ratios
│   └── runner.py            # routes registry -> fetchers -> DB
├── storage/db.py            # SQLite: idempotent upsert / read / coverage
├── app.py                   # Streamlit multi-tab dashboard
├── seed_demo.py             # synthetic data for first-run preview
├── .github/workflows/update-data.yml   # scheduled refresh
└── crontab.example          # local scheduling alternative
```

The design rule: **the registry is the only place indicators are defined.**
Fetchers and the UI both derive from it, so adding a series is a one-line edit.

## What's automated vs. what needs work

| Source | Status |
|---|---|
| FRED (US CPI, yields, India CPI/GDP mirrors) | ✅ hands-free with API key |
| yfinance (USD/INR, DXY, copper/gold) | ✅ hands-free |
| NOAA SOI | ✅ scraper included (HTML + fixed-width fallback) |
| RBI files, MOSPI, eaindustry, FADA, PPAC, GST, DGCA | ⚠️ `manual` — need per-source parsers |

The `manual` indicators are real entries in the registry but have no fetcher
yet, because those are PDF/Excel publications with shifting layouts and no API.
Wire them up one at a time by pointing `indicator.url` at the actual export and
adding a small parser keyed off `indicator.key`.

## Legal / ethical scraping notes — read before scaling up

- Prefer official APIs and bulk-download files over HTML scraping wherever they
  exist (FRED, data.gov.in have APIs; RBI/MOSPI publish Excel).
- Check each site's `robots.txt` and terms of use. S&P Global PMI is **licensed**
  data — store the headline number for personal use, don't redistribute.
- The base fetcher rate-limits (one request every ~0.5s) and sends a descriptive
  User-Agent. Keep it that way; don't hammer government servers.
- This is for personal research. Always verify against the primary release
  before making an investment decision.
```
