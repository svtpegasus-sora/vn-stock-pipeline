# vn-stock-pipeline

**English** · [Tiếng Việt](README.vi.md)

[![CI](https://github.com/svtpegasus-sora/vn-stock-pipeline/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/svtpegasus-sora/vn-stock-pipeline/actions/workflows/ci.yml)

A daily data pipeline for Vietnamese stocks: it collects prices, checks and models them, backtests a trading signal, and
serves the results in a dashboard and an API.

### [▶ Open the live demo](https://vn-stock-pipeline-r8nsg3x8uxtgxnhlyqtvjm.streamlit.app/)

No login needed. The demo uses made-up prices for 40 imaginary stocks. The dashboard text is in Vietnamese.

[![Dashboard home page in demo mode. The yellow box says, in Vietnamese, that this is generated sample data, not real prices](docs/img/demo.png)](https://vn-stock-pipeline-r8nsg3x8uxtgxnhlyqtvjm.streamlit.app/)

*Demo mode. The yellow box says: "This is computer-generated sample data, not real prices, not investment advice."*

**Built with:** Python · Parquet · DuckDB · dbt · scikit-learn · Streamlit · FastAPI · Dagster · pytest · GitHub Actions

## The problem

Free Vietnamese stock data is easy to look at but hard to analyse:

- The free sources are undocumented chart APIs. Some return prices in VND, others in thousands of VND.
- Past prices change. After a dividend or a share split, the source recalculates the whole price history.
- Lists of large stocks only show today's members. Companies that failed or were removed disappear from view.

The goal is one clean price table that can be rebuilt from raw files, with automatic checks, so that the analysis on
top of it can be trusted.

| | |
|---|---|
| **Data** | 1,074,340 daily price rows for 417 stocks, from January 2015 to 22 December 2026 |
| **Coverage** | 412 stocks on HOSE (the Ho Chi Minh City Stock Exchange) and 5 that left it |
| **Checks** | 146 Python tests, 51 dbt tests on the sample build, 9 data checks after each daily run |
| **Output** | 5-page dashboard and a read-only API with 14 endpoints |

The real prices are not in this repository, because the sources do not clearly allow redistribution.

## Architecture

```mermaid
flowchart TD
    API1["Price APIs<br/>VNDirect, then Vietcap, then Entrade"]
    API2["Vietcap price board<br/>foreign investor trades"]
    API3["Stock lists (Vietcap) and<br/>HOSE notices (VN30 history)"]

    ING["ingest/<br/>3 s between calls, retries,<br/>raw responses kept"]
    PQ["Parquet files<br/>prices, stock lists, foreign trades"]
    QC["ingest/quality.py<br/>9 data checks, report only"]

    subgraph DB["DuckDB warehouse"]
        DBT["dbt: staging, then marts<br/>with dbt tests"]
        SIGT["signals tables"]
    end

    SIG["signals/<br/>tonight's picks"]
    BT["backtest/<br/>run by hand"]
    REP["CSV reports"]
    EXP["app/export.py<br/>small Parquet extract"]
    UI["Streamlit dashboard"]
    API["FastAPI service"]

    API1 -->|daily| ING
    API2 -->|daily| ING
    API3 -->|run by hand| ING
    ING --> PQ
    PQ --> QC
    PQ -->|prices, stock lists| DBT
    DBT --> SIG --> SIGT
    DBT --> BT --> REP
    DBT --> EXP
    SIGT --> EXP
    PQ -->|foreign trades| EXP
    EXP --> UI
    EXP --> API
    REP --> UI
    REP --> API
```

Windows Task Scheduler starts [`ingest/run_all.py`](ingest/run_all.py) at 16:00 on weekdays, after the market closes. If
a price update fails, dbt does not run. If dbt fails, no signals are produced. The same steps are also defined as a
[Dagster](orchestration/definitions.py) asset graph, with its own schedule switched off so that nothing runs twice.

## Key engineering decisions

### 1. Parquet and DuckDB instead of PostgreSQL

- **Problem:** an earlier version used PostgreSQL in Docker and downloaded the full history on every run.
- **Choice:** Parquet files hold the raw data. dbt builds a DuckDB file from them.
- **Why:** there is no server to run. The raw prices took 19 MB when the full history was loaded, and the warehouse can
  be rebuilt from them.
- **Trade-off:** DuckDB allows one writer at a time and this setup runs on one machine. The PostgreSQL files in
  [`docs/postgres/`](docs/postgres/) are an untested example.

Evidence: [docs/legacy.md](docs/legacy.md), [docs/architecture.md](docs/architecture.md)

### 2. The dashboard and API never open the warehouse

- **Problem:** an open dashboard, even a read-only one, could lock the DuckDB file and make the 16:00 build fail.
- **Choice:** a last step exports a small set of Parquet files. The dashboard and API read only those and the CSV reports.
- **Why:** both can stay open during the build. Each file is written to a temporary name and then renamed, so a reader
  never sees half a file.
- **Trade-off:** one more step to run, and the pages are only as fresh as the last export.

Evidence: [app/export.py](app/export.py), [api/store.py](api/store.py)

### 3. Reload a stock's whole history when its past prices change

- **Problem:** the sources only give adjusted prices. A dividend changes old rows, so appending new days would mix two
  price scales.
- **Choice:** each daily run downloads the last 10 days again. If a stored close differs by more than 0.1%, or another
  source answered, that stock is reloaded from 2015, from one source only.
- **Why:** most runs only add one row per stock, and one stock never mixes two sources.
- **Trade-off:** a change that does not show in those 10 days is missed. The original, unadjusted prices are not available.

Evidence: [ingest/daily.py](ingest/daily.py), [tests/test_daily.py](tests/test_daily.py)

### 4. Keep future data out of the backtest

- **Problem:** a backtest that uses tomorrow's data by accident looks good and means nothing.
- **Choice:** a signal uses data up to the close of day S and buys at the next open. For each test year, the model trains
  only on trades whose result was known before that year. The probability cut-off is also chosen from earlier years only.
- **Why:** tests replace all prices after a date with random values and check that earlier features, rule signals and
  finished trades stay the same.
- **Trade-off:** training runs once per year of data, and the first test year is used up by choosing the cut-off.

Evidence: [backtest/tests/test_no_lookahead.py](backtest/tests/test_no_lookahead.py), [backtest/nested.py](backtest/nested.py)

### 5. Use the VN30 list as it was on each day

- **Problem:** VN30 is the group of 30 large, heavily traded HOSE stocks, reviewed every six months. Testing the past on
  *today's* 30 only tests the survivors. This is called survivorship bias.
- **Choice:** rebuild the membership history since July 2014 from public HOSE notices, and load prices for the former
  members, including five that left the exchange.
- **Why:** the effect is large. The same type of model earned +1.28% per trade on today's list, but +0.29% on the correct
  list.
- **Trade-off:** it needs PDF parsing and a manual update after each review. The parsed lists were not compared by hand
  with every PDF.

Evidence: [backtest/reports/survivorship.md](backtest/reports/survivorship.md), [docs/data-sources.md](docs/data-sources.md)

### 6. Flag suspicious data instead of deleting it

- **Problem:** a strange price can be an error, a trading halt or a first day of trading. One rule cannot decide.
- **Choice:** a versioned [data contract](contracts/raw_schema.md) fixes the raw format. dbt removes duplicates, repairs
  high/low values but keeps the originals, and adds flags such as "no volume" or "extreme move". Broken keys or impossible
  prices fail the build. Unusual but possible cases only warn.
- **Why:** nothing is hidden, and each user of the data decides what to skip. The model, for example, skips extreme moves.
- **Trade-off:** warnings need a person to read them. The nine checks on raw files only report; they do not stop the run.

Evidence: [stg_daily_prices.sql](dbt/models/staging/stg_daily_prices.sql), [dbt/tests/](dbt/tests/), [ingest/quality.py](ingest/quality.py)

## Backtest results

> **Not investment advice.** These are results on past data. The project is an engineering exercise, not a strategy to
> trade.

**Short answer: the model made money on paper, but less than simply holding the VN30 stocks.**

The rule is to buy at the next open and sell at the close two trading days later. This follows T+2 settlement: in
Vietnam, shares bought today arrive two trading days later and cannot be sold before that. Results include a 0.15% fee on
each side and a 0.1% sales tax. The test period is 2019 to 22 December 2026.

| Strategy, on the correct VN30 list for each day | Trades | Winning trades | Average per trade, after costs | Largest fall from a peak |
|---|---:|---:|---:|---:|
| Model in use, trained on heavily traded HOSE stocks | 220 | 57.3% | +1.14% | −13% |
| Same type of model, trained on VN30 only | 206 | 54.9% | +0.29% | −18% |
| VN30-only model with a fixed 0.55 cut-off | 1,197 | 50.0% | −0.09% | −48% |
| Best simple rule (5-day average price above 20-day) | 628 | 47.1% | −0.06% | −25% |
| Buy every VN30 stock every day | 59,460 | 42.9% | −0.34% | −90% |

**What did not work**

- 100 million VND grew to 128 million with the model and to 185 million by holding all VN30 stocks. The model fell less
  at its worst point (−13% against −41%), but it held cash most of the time.
- 215 of the 220 trades are from 2019 to 2022. There were 3 in 2023, 2 in 2024 and none after that.
- The model barely separates good trades from bad ones. Its AUC was 0.51 to 0.56 per year, where 0.5 is a coin flip.
- Costs decide the result. The VN30-only model with a fixed cut-off is slightly positive at a 0.10% fee and negative at
  0.15%.

**Limits of the test**

- The model in use was picked by comparing options over this same period, so +1.14% is probably too optimistic.
- Its training data still has some survivorship bias: apart from former VN30 members, it covers only stocks listed today.
- Slippage (getting a worse price than expected) and limits on how much can be bought are not included.
- The "hold VN30" figure is an equal-weight index calculated in this project, before trading costs. It is not the
  official VN30 index.
- The 185 million and −41% figures come from the dashboard on real data on 22 December 2026
  ([screenshot](https://github.com/svtpegasus-sora/vn-stock-pipeline/blob/53c786c/docs/img/dashboard-model.png),
  [code](app/views/model.py)). They cannot be recalculated from this repository, because the real prices are not in it.

Full reports, in Vietnamese: [model in use](backtest/reports/tonight_config.md),
[survivorship bias](backtest/reports/survivorship.md), [fees](backtest/reports/fee_sensitivity.md),
[AUC by year](backtest/reports/hose_model.md). The demo shows different numbers because its prices are made up.

## Run it yourself

You need Python 3.12. No account and no real data are needed. The commands below were
tested on Linux.

**Dashboard with sample data**

```bash
git clone https://github.com/svtpegasus-sora/vn-stock-pipeline.git
cd vn-stock-pipeline
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

Then open <http://localhost:8501>.

**Tests**

```bash
pip install -r requirements.txt -r requirements-dev.txt
pip install -r backtest/requirements-backtest.txt -r dbt/requirements-dbt.txt
ruff check .
pytest
```

Two tests are skipped here: one needs Dagster, the other needs the real data. The next command builds the dbt models on
the sample seeds, in memory. One warning about missing trading days is expected, because the gap is in the sample on
purpose.

```bash
(cd dbt && DBT_PROFILES_DIR=. dbt build --target ci)
```

**API with sample data** (after the installs above)

```bash
VN_STOCK_DASHBOARD=app/sample VN_STOCK_REPORTS=app/sample uvicorn api.main:app --port 8000
```

In a second terminal, or open the Swagger page at <http://localhost:8000/docs>:

```bash
curl "http://localhost:8000/health"
curl "http://localhost:8000/v1/prices/M07?page_size=1"
curl "http://localhost:8000/v1/vn30?date=2022-01-04"
```

## What I would do next

1. Update the VN30 history automatically after each review. Today it is a manual step.
2. Add an official trading calendar. Holidays are now worked out from the data.
3. Track the result of each nightly signal, to compare live results with the backtest.
4. Add an English version of the dashboard.

## More detail

[Architecture](docs/architecture.md) · [Data contract](contracts/raw_schema.md) · [dbt project](dbt/README.md) ·
[Signals](signals/README.md) · [Dashboard](app/README.md) · [API](api/README.md) ·
[Data sources](docs/data-sources.md) (Vietnamese) · [Work log](progress/) (Vietnamese)
