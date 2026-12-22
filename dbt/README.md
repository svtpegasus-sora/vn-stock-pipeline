# dbt: vn_stock (dbt-duckdb)

Builds `warehouse/dev.duckdb` from the raw Parquet files (contracts/raw_schema.md, v2).

```
cd dbt
set DBT_PROFILES_DIR=.            # PowerShell: $env:DBT_PROFILES_DIR="."
dbt build                         # target dev: reads %DATA_DIR%/raw/... (default D:/Projects/Stock/data)
dbt build --target ci             # seeds only, in memory (what CI runs)
dbt build --vars "{raw_mode: seed}"   # seeds into the dev warehouse, when there is no Parquet yet
dbt docs generate && python scripts/check_docs.py   # every column must have a description
```

Env: `DATA_DIR` (falls back to `VN_STOCK_DATA`) = the `data` folder; `VN_STOCK_WAREHOUSE` = DuckDB file for dev.
Threads: 4. Packages: none (generic tests in `macros/tests`), so `dbt deps` needs no network.

## Layers
| Schema | Model | Grain | Notes |
|---|---|---|---|
| staging | base_daily_prices | symbol, trade_date | contract types, duplicates dropped (newest ingested_at wins) |
| staging | stg_universe | symbol, grp | today's VN30 / HOSE lists |
| staging | stg_trading_calendar | date | a date is a session when >= 50% of listed symbols traded |
| staging | stg_daily_prices | symbol, trade_date | OHLC repaired, flags: off calendar, zero volume, gaps, limit breach, extreme move |
| marts | fct_daily_prices | symbol, session | on-calendar rows only; the app's price table; incremental (check: `python scripts/check_incremental.py`) |
| marts | dim_trading_calendar | session | session_idx, next sessions D+1..D+3 |
| marts | dim_symbol | symbol | history range, in_vn30, in_hose (today), ever_in_vn30 |
| marts | dim_vn30_membership | symbol, period | VN30 membership history (contract v4): point-in-time universe for backtests |
| marts | mart_indicators | symbol, session | MA5/20/50, RSI14, ATR14 (simple averages), vol_ratio20, ret_t2/ret_t3 (future labels) |
| marts | mart_data_quality | symbol (+ `_ALL_`) | counts of every quality flag |
| snapshots | snap_universe | symbol, grp, period | VN30/HOSE membership history from the first run on (`dbt snapshot`) |
| signals | signals_daily, signals_tonight | | written by `python -m signals.tonight`, not by dbt |

## Data quirks handled in staging (docs/data-sources.md)
- 23-24/01/2018 exist only for symbols then on HNX/UPCoM: not market sessions, dropped from fct (92 rows).
- high/low not covering open/close (356 rows): repaired, originals in raw_high/raw_low, flag is_ohlc_repaired.
- Zero-volume sessions (68k rows, illiquid symbols): kept, flag is_zero_volume; the backtest does not buy on them.
- Moves beyond the 7% HOSE limit (first sessions, HNX/UPCoM periods, adjustment gaps): warn test; > 30% flagged
  is_extreme_move and ignored by signals.

## Tests
Errors: keys unique and not null, high >= low and covering open/close, prices > 0, volume >= 0, RSI in 0..100,
fct dates in the calendar. Warnings: moves beyond the HOSE limit, session gaps, VN30 symbols behind the last session.
