# PRICEWISE AI

Local-first AI product research and international price-tracking agent.
Runs entirely on your Windows laptop — no cloud hosting, no Docker, no paid
server required.

```
Find me a Lenovo ThinkPad laptop with 16 GB RAM and 512 GB SSD.
Search India, USA, UK, UAE and Germany. Compare prices in INR and tell me
whether importing it to India is worthwhile.
```

The agent parses the request, searches your configured marketplaces per
country, converts every price to INR (recording the rate and its source),
classifies which listings are the same configuration, estimates import
costs for India, produces a full sourced report, and can track prices over
time with target-price alerts.

## Features

- **Natural-language research** — deterministic parser always works; Gemini
  refines the parse when a key is configured.
- **Multi-country search** — India, USA, UK, UAE, Germany (easily extensible
  in `config/countries.py`).
- **Provider adapters** — SerpApi (Google Shopping), eBay Browse API, and a
  clearly-marked simulated **demo provider** so everything works with no keys.
- **Currency conversion** — live rates via open.er-api.com or
  openexchangerates.org, cached and recorded per comparison; offline
  fallback rates are always labelled as estimates.
- **Product matching** — exact / similar / related / not-comparable
  classification with the differences explained.
- **Specification normalization** — per-category schemas (laptop,
  smartphone, monitor) with extensible fields.
- **Import cost analysis** — India landed-cost estimates using published
  CBIC slabs; when no reliable slab applies it says
  *"Import cost unavailable – verify with the relevant customs authority."*
- **Price tracking** — append-only price history, charts, target-price
  alerts, configurable intervals (active while the app is open).
- **Full report** — 7 sections: search summary, price table, spec
  comparison, international costs, recommendations, sources, agent notes.

## Installation (Windows 10/11)

```powershell
git clone <your-repo-url> pricewise-ai
cd pricewise-ai
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # then edit .env to add keys
```

Or simply double-click **`start.bat`** — it creates the venv, installs
dependencies the first time only, and launches the app.

## Run

```powershell
start.bat
```
or manually:
```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

The dashboard opens at **http://localhost:8501**.

## API configuration (all optional)

Copy `.env.example` to `.env` and fill in what you have:

| Key | Purpose |
|---|---|
| `GEMINI_API_KEY` | AI parsing refinement (app works without it) |
| `SERPAPI_API_KEY` | Google Shopping search |
| `EBAY_APP_ID` + `EBAY_CERT_ID` | eBay Browse API |
| `OPEN_EXCHANGE_RATES_APP_ID` | Optional; free open.er-api.com used otherwise |

Keys are never displayed after saving, never written to the database, and
never logged. With no keys the app runs in **demo mode**: all listings are
simulated and marked `SIMULATED` everywhere.

## Database

SQLite (`data/pricewise.db`), created automatically on first start via
SQLAlchemy. Price history is append-only; existing rows are never
overwritten. To reset, close the app and delete the file.

## Tests

```powershell
python -m pytest tests/ -q
```

49 tests cover the 12 required scenarios: parsing, matching different RAM
configurations, multi-currency comparison, provider failures, tracking,
history, alerts, report reopening and credential-free demo mode.

## Known limitations (beta)

- **Demo data is simulated.** Only SerpApi/eBay searches return real
  listings; everything else is generated locally for testing.
- **Import duties are estimates** from published CBIC slabs; actual charges
  vary by classification and courier. Always verify with CBIC.
- **Tracking runs only while the app is open** — no background service.
- SerpApi location parameters improve but do not guarantee coverage of
  every local store in a country.
- Retailer-specific warranty, shipping and stock details depend on what
  each provider returns.
- No scraping, CAPTCHA bypassing, or anti-bot circumvention is performed —
  only official APIs and permitted data access.

## Project structure

```
app.py                  Streamlit entry point
config/                 settings (.env), country configs
agent/                  orchestrator, task parser, matcher, specs, recommendations, report
providers/              base interface, SerpApi, eBay, demo, currency
services/               search, comparison, import cost, tracking, alerts
database/               SQLAlchemy models, engine, repository
ui/                     dashboard, research, comparison, tracker, history, settings
utils/                  currency, validators, logger, helpers
tests/                  pytest suite
```
