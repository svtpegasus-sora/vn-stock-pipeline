# Architecture

```mermaid
flowchart LR
    subgraph sources["Public chart APIs (no login)"]
        D["VNDirect dchart<br/>(primary)"]
        V["Vietcap<br/>(fallback 1)"]
        E["Entrade<br/>(fallback 2)"]
    end

    subgraph ingest["ingest/ (Python, requests)"]
        H["PoliteSession<br/>≥3 s between calls, retries,<br/>honest User-Agent"]
        B["backfill.py<br/>full history since 2015"]
        I["daily.py<br/>incremental + re-adjustment check"]
    end

    subgraph lake["D:\Projects\Stock\data (not in git)"]
        R["raw/_responses/<br/>every API response, for replay"]
        P["raw/daily_prices/&lt;SYMBOL&gt;.parquet<br/>contract: contracts/raw_schema.md"]
    end

    subgraph wh["warehouse/dev.duckdb (one per worktree)"]
        S["dbt-duckdb: staging → marts<br/>tests, indicators"]
        G["T+2 signals from backtest<br/>(signals/README.md)"]
    end

    A["app/ Streamlit<br/>read_only"]

    D & V & E --> H --> B & I
    B & I --> R
    B & I --> P
    P --> S --> G
    S --> A
    G --> A
```

## Components

| Part | Owner | What it does |
|---|---|---|
| `ingest/http.py` | data | One HTTP session for all sources: minimum 3 s between calls, 3 tries with backoff, no retry on 4xx except 429 |
| `ingest/sources.py` | data | Request builders and pure parsers per source; converts thousand VND to VND; keeps only closed sessions |
| `ingest/backfill.py` | data | Full history per symbol, tries sources in order, saves the raw response, replaces the symbol's Parquet file |
| `ingest/daily.py` | data | Re-fetches a 10-day overlap: appends new sessions, or reloads the symbol if the source re-adjusted history |
| `ingest/store.py` | data | Parquet schema of the contract, atomic replace (`.tmp` then rename) |
| `contracts/raw_schema.md` | data | The only interface between ingestion and transformation |
| `dbt/` | transform | dbt-duckdb project reading the Parquet files; staging, marts, data tests, indicators |
| `signals/` | transform | Backtest and the T+2 signal table |
| `app/` | data | Streamlit app; finds the price table, computes SMA20/50 and RSI14, shows tonight's signals |
| `.github/workflows/ci.yml` | data | ruff, pytest (no network, empty data dir), dbt build on seeds |

## Design choices

- **No server, no Docker.** Parquet files are the shared source of truth; DuckDB rebuilds the warehouse from them in
  seconds, so each worktree can have its own `dev.duckdb` and nothing needs to run in the background.
- **One file per symbol.** About 3 000 rows per symbol, so rewriting a symbol is cheap. That makes re-adjustment easy:
  when a dividend changes the adjusted history, the whole symbol is reloaded from a single source.
- **Raw responses are kept.** Any parsing bug can be fixed and replayed without calling the sources again.
- **Adjusted prices only.** None of the free VN sources returns unadjusted history (see `docs/data-sources.md`).
- **Two parallel workstreams.** Data and app on branch `p1-data`, transformation and signals on `p2-dbt`, joined by
  the data contract and fast-forward merges into `main`.
