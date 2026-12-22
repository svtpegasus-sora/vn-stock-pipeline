# vn-stock-pipeline

A small, reproducible data pipeline for daily prices of Vietnam's VN30 stocks: public APIs → Parquet → DuckDB (dbt)
→ Streamlit, plus T+2 signals derived from a backtest. Built as a Data Engineering portfolio project.

> Signal results come from historical data only. They are **not investment advice**.

## The problem

Vietnamese market data is easy to look at but awkward to analyse: free sources are undocumented chart APIs, units
differ (VND vs thousand VND), and prices are re-adjusted after every dividend, so yesterday's history can change
today. The goal is one clean, replayable table of daily prices that downstream models can trust, and that can be
rebuilt from scratch at any time.

## Architecture

```mermaid
flowchart LR
    API["Public chart APIs<br/>VNDirect · Vietcap · Entrade"] --> ING["ingest/<br/>polite downloader"]
    ING --> RAW["raw responses<br/>(replay)"]
    ING --> PQ["Parquet<br/>1 file per symbol"]
    PQ --> DBT["dbt-duckdb<br/>staging → marts"]
    DBT --> SIG["T+2 signals<br/>(backtest)"]
    DBT --> APP["Streamlit app"]
    SIG --> APP
```

Details and design choices: [docs/architecture.md](docs/architecture.md). Source evaluation:
[docs/data-sources.md](docs/data-sources.md). Data contract: [contracts/raw_schema.md](contracts/raw_schema.md).

- **Sources**: VNDirect dchart (primary), Vietcap and Entrade (fallbacks). Yahoo Finance was evaluated and excluded
  because its terms forbid automated collection.
- **Politeness**: at least 3 s between calls, retries with backoff, an honest User-Agent, no login.
- **Storage**: Parquet (zstd), one file per symbol, replaced atomically; every API response kept for replay.
- **Incremental loads**: a 10-day overlap is re-fetched each day; if stored prices no longer match, the source has
  re-adjusted history and the symbol is reloaded in full.
- **Warehouse**: DuckDB built by dbt from the Parquet files; one file per working copy, never committed.

## Run it (Windows, Python 3.12)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt

$env:VN_STOCK_DATA = "D:\Projects\Stock\data"   # where Parquet and raw responses live (this is the default)

python -m ingest.backfill          # full VN30 history since 2015, about 2 minutes (30 calls, 3 s apart)
python -m ingest.daily             # afterwards: once a day after 15:00 Vietnam time
python -m ingest.daily FPT HPG     # or only a few symbols

python -m app.dev_warehouse        # optional: a quick DuckDB view over the Parquet files if dbt has not run
streamlit run app/streamlit_app.py

pytest                             # no network needed
ruff check .
```

Logs go to `<VN_STOCK_DATA>\logs\ingest.log`. Exit code is 1 if any symbol failed.

### Scheduling and orchestration

- **Windows Task Scheduler** (production): task `VnStock_DailyIngest` runs `python -m ingest.run_all` at 16:00 Vietnam
  time on weekdays, only while the user is logged on: prices for every stored symbol, the foreign-flow snapshot, then
  `dbt build` and `python -m signals.tonight` (`ingest/transform.py`) using the code and warehouse of the `main`
  checkout. A failed step stops the steps that depend on it (no dbt build after a price failure, no signals after a
  failed build); each step logs to `<VN_STOCK_DATA>\logs\` (`ingest.log`, `dbt_build.log`, `signals_tonight.log`).
  `--ingest-only` skips dbt and signals. Disable: `schtasks /Change /TN VnStock_DailyIngest /DISABLE`; remove:
  `schtasks /Delete /TN VnStock_DailyIngest /F`.
- **Dagster** (optional, `pip install -r requirements-orchestration.txt`): `dagster dev -m orchestration.definitions`
  shows the asset graph (universe → prices → foreign flows; prices → dbt models → signals_tonight) with run history.
  Job `daily_pipeline` does what the Windows task does. Its schedule exists but is off by default so it never
  duplicates the Windows task.

## Demo

![FPT: adjusted close with SMA20/SMA50, volume and RSI14](docs/img/demo.png)

Retake with `python -m app.screenshot` while the app runs (uses the installed Edge or Chrome).

## Data as of 22 Dec 2026

30 symbols, 74 605 daily rows from 5 Jan 2015 (or the listing date) to 21 Dec 2026. Per-symbol counts and the
anomalies found are listed in [docs/data-sources.md](docs/data-sources.md).

## Limitations

- **Survivorship bias**: the universe is today's VN30 applied to the whole history. Stocks that left the basket or were
  delisted are missing, so backtests on this universe look better than reality.
- **Adjusted prices only**: no free source here provides unadjusted history; adjustment factors differ slightly between
  sources, which is why one symbol is never mixed across sources.
- **Unofficial APIs**: the sources are chart endpoints of broker websites, without a stability promise or published
  rate limits. They can change or block access at any time. Data is for personal research and is not redistributed
  (`data/` is git-ignored; CI uses synthetic seeds).
- **Calendar**: "closed session" means after 15:00 Vietnam time by the machine's clock; holidays are inferred from the
  data, not from an exchange calendar.
- **Daily bars only**: no intraday data. Foreign-investor flows are snapshotted daily from 22 Dec 2026 on; no earlier history.

## Repository layout

```
ingest/      downloader: http session, source parsers, backfill, daily, universe, foreign flows
orchestration/  Dagster assets and job
contracts/   raw data contract (Parquet schema and guarantees)
app/         Streamlit app and its read-only queries
dbt/         dbt-duckdb project (transformation workstream)
signals/     backtest and T+2 signal table (transformation workstream)
docs/        architecture, data sources, plan, legacy notes
tests/       pytest, no network
progress/    work logs of the two parallel workstreams (Vietnamese)
```
