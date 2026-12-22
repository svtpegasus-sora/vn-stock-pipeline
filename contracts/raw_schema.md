# Data contract: raw daily prices

Owner: Phiên 1 (`ingest/`). Consumers: Phiên 2 (dbt), `app/`. Changes to this file are announced in
`progress/phien-1.md` and need a new `contract_version` line below.

contract_version: 3 (2026-12-22): foreign-flow snapshots added (`raw/foreign_flows/`).
contract_version: 2 (2026-12-22): `daily_prices` may hold symbols beyond VN30; universe files added.
contract_version: 1 (2026-12-22)

## Location and layout
- Root: `D:\Projects\Stock\data\raw\daily_prices\` (override with env var `VN_STOCK_DATA`, the parent `data` dir).
- One Parquet file per symbol: `daily_prices/<SYMBOL>.parquet` (e.g. `FPT.parquet`). No partition folders.
- Read everything with DuckDB: `read_parquet('<root>/raw/daily_prices/*.parquet')`.
- Files are replaced atomically (written to `*.parquet.tmp`, then renamed). A reader never sees a half-written file,
  but a file can change between two runs. Only Phiên 1 writes here.
- Raw API responses are kept under `data/raw/_responses/<source>/<SYMBOL>/<YYYYMMDD_HHMMSS>.json` for replay.

## Universes (v2)
- `daily_prices/` holds every downloaded symbol (VN30 and, from v2, all HOSE stocks). Filter by universe, do not
  assume the folder equals VN30.
- `D:\Projects\Stock\data\raw\universe\<GROUP>.parquet`, e.g. `VN30.parquet`, `HOSE.parquet`: columns
  `symbol` (string), `grp` (string), `as_of` (date32, the day the list was taken). One snapshot per group, replaced
  on refresh. Only 3-letter stock codes (no ETFs or fund certificates).
- These are current memberships only (survivorship bias, see docs/data-sources.md).

## Columns
| Column | Parquet type | Null | Meaning |
|---|---|---|---|
| symbol | string | no | Ticker, upper case, e.g. `FPT` |
| trade_date | date32 | no | Trading session date (Vietnam calendar, UTC+7) |
| open | double | yes | Price in VND (not thousand VND) |
| high | double | yes | VND |
| low | double | yes | VND |
| close | double | no | VND |
| volume | int64 | yes | Matched (order-book) volume, shares |
| is_adjusted | bool | no | `true`: prices adjusted backward for dividends, stock dividends, splits, rights, as delivered by the source |
| source | string | no | `vndirect_dchart`, `vietcap` or `entrade` |
| ingested_at | timestamp (us, UTC) | no | When this row was last written |

## Guarantees
- Key `(symbol, trade_date)` is unique across the dataset.
- Only closed sessions: a candle for today is written only after 15:00 Vietnam time.
- No weekend rows; no filler rows for holidays (sources that fill holidays are not used, see `docs/data-sources.md`).
- `low <= min(open, close)` and `high >= max(open, close)` are NOT guaranteed in raw: checks belong to dbt staging.
- Adjusted history changes after each corporate action. When the downloader sees that already stored prices no
  longer match the source, it rewrites that symbol's whole history (new `ingested_at` for every row).
  Downstream models must not assume old rows are immutable.

## Foreign flows (v3)
- `D:\Projects\Stock\data\raw\foreign_flows\<YYYY-MM-DD>.parquet`, one file per closed session, replaced atomically.
  Read all with `read_parquet('<root>/raw/foreign_flows/*.parquet')`. Written by `python -m ingest.foreign` (daily job).
- History starts 2026-12-22 (first run); there is no backfill. Missing days = the job did not run that day.
- Key `(symbol, trade_date)` unique. Source `vietcap_board`; values are the session totals shown after the close.

| Column | Parquet type | Null | Meaning |
|---|---|---|---|
| symbol | string | no | Ticker |
| trade_date | date32 | no | Session the board showed |
| foreign_buy_volume / foreign_sell_volume | int64 | yes | Shares bought / sold by foreign investors (matched, whole session) |
| foreign_buy_value / foreign_sell_value | double | yes | VND |
| current_room | int64 | yes | Shares foreigners may still buy |
| total_room | int64 | yes | Foreign ownership limit in shares |
| listed_share | int64 | yes | Listed shares |
| source | string | no | `vietcap_board` |
| ingested_at | timestamp (us, UTC) | no | Snapshot time |

## Not in this contract (yet)
- Unadjusted prices, foreign-flow history before 2026-12-22, index values, VN30 membership history.
