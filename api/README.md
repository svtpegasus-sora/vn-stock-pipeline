# api/ — read-only HTTP API

FastAPI over the same data the dashboard shows: prices per symbol, VN30 membership on any date, daily market
overview, tonight's signals, backtest results, data freshness and data-quality results.

```
python -m app.export                     # after dbt build and signals.tonight (signals/README.md, Daily run)
uvicorn api.main:app --port 8000         # http://localhost:8000/docs  (Swagger, descriptions in Vietnamese)
```

Results from past data, not investment advice.

## Endpoints

| Path | What |
|---|---|
| `GET /health` | `ok` / `no_data`, last session. Not rate limited. |
| `GET /v1/freshness` | last session, last ingest, extract time, row counts |
| `GET /v1/symbols` | symbols; `in_vn30`, `prefix`, paged |
| `GET /v1/symbols/{symbol}` | one symbol |
| `GET /v1/prices/{symbol}` | daily OHLCV + MA20/MA50/RSI14; `start`, `end`, `order`, paged (newest first) |
| `GET /v1/vn30?date=` | VN30 members on a date (point in time, from 28/07/2014) |
| `GET /v1/market` | per session: VN30 change, HOSE breadth, value traded; paged |
| `GET /v1/signals/latest`, `/v1/signals/{date}` | model probabilities for the VN30 members, picks, entry/exit dates |
| `GET /v1/backtest` | the four configurations of `backtest/tonight_config.py` and the one in use |
| `GET /v1/backtest/equity`, `/yearly` | equity curve and per-year results; `config=hose|vn30` |
| `GET /v1/quality`, `/v1/quality/{symbol}` | anomaly counts (flagged, not deleted) and the last dbt build |

## Design

- **Never opens DuckDB.** Reads `warehouse/dashboard/*.parquet` (written atomically by `python -m app.export`) and
  `backtest/reports/*.csv`, so it can run through the 16:00 build. Files are cached in memory and re-read when their
  modification time changes; a new export shows up without a restart.
- **Errors have one shape:** `{"error": {"code", "message", "details"}}` with 404 (unknown symbol, date or page),
  422 (bad parameter, e.g. `start` after `end`), 405 (anything but GET), 429 (rate limit, with `Retry-After`) and
  503 (extract not built yet, names the missing file).
- **Paging:** `page` from 1, `page_size` (max 1000 for prices and market, 500 for symbols); responses carry `total`
  and `total_pages`.
- **Rate limit:** sliding window per client IP, in memory (one local process). `VN_STOCK_API_RATE_LIMIT` requests per
  minute, default 60, `0` turns it off. Headers `X-RateLimit-Limit` / `X-RateLimit-Remaining`.
- **Settings:** `VN_STOCK_DASHBOARD`, `VN_STOCK_REPORTS` point at other folders (the tests use this).
- Local only: no auth, no deployment. `/docs` loads the Swagger UI scripts from a CDN in the browser.

Tests: `pytest api` (hand-made extract in a temp folder, plus a smoke test on the real extract when present).
