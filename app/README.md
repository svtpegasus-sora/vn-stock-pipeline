# app: dashboard

A Streamlit dashboard for people who do not follow stocks, code or statistics. Every page opens with one plain
Vietnamese sentence that states the takeaway, then a chart that shows it; terms are explained under
"Nghĩa là gì?". **Results come from past data and are not investment advice.**

```
python -m app.export                  # refresh the extract (a few seconds)
streamlit run app/streamlit_app.py    # from the repository root, so .streamlit/config.toml (theme) applies
```

| Page | Question it answers | Data |
|---|---|---|
| Thị trường hôm nay | How did the market do today and this year? Which VN30 stocks moved most? | `market`, `prices`, `symbols` |
| Một mã cổ phiếu | What is this stock's price doing, how much is traded, are foreigners buying? | `prices`, `foreign_flows` |
| Mô hình có kiếm được tiền không? | What would 100 million VND have become with the model vs holding VN30? | `backtest/reports/tonight_config_*.csv`, `survivorship.csv`, `market` |
| Tín hiệu hôm nay | Which stocks did the model pick tonight, and if none, why? | `signals` |
| Dữ liệu đến từ đâu? | Where the data comes from, how fresh it is, what was cleaned | `meta`, `quality`, `calendar`, `tables`, `dbt_results` |

## Demo mode

Without `warehouse/dashboard/meta.parquet` (a fresh clone, the public link) the app reads `app/sample/` instead and every
page says that the data is made up. Once `python -m app.export` has run, the real extract is used and nothing else changes.

`python -m app.make_sample` rewrites the sample (about a minute, fixed seed): invented prices for 40 imaginary stocks go
through the project's own dbt build, backtest, signals and export, so the schema is the real one. Rerun it after changing
the columns of the extract. The survivorship chart is the one exception: it always shows the committed real averages, and
says so.

Deploy on Streamlit Community Cloud: repository `svtpegasus-sora/vn-stock-pipeline`, branch `main`, main file
`app/streamlit_app.py`, Python 3.12 (Advanced settings). No secrets. It installs `app/requirements.txt`, not the one in
the root.

## Why an extract

The app never opens `warehouse/dev.duckdb`. A DuckDB file allows one writer, and a dashboard holding even a
read-only connection would make the 16:00 `dbt build` fail. `python -m app.export` opens the warehouse read-only for
a few seconds, writes `warehouse/dashboard/*.parquet` (each file replaced atomically) and closes it; the app reads
only those files and `backtest/reports/*.csv`. Run it as the last step of the daily run (signals/README.md).

What the extract computes:
- `market`: equal-weight VN30 index (members on each day, dividends included, base 100 on 05/01/2015), HOSE-wide
  advancers and decliners and traded value. A session counts for HOSE-wide numbers only when at least 80% of the usual
  number of symbols have a row (the latest day can be partial while the ingest runs). Extreme moves flagged by dbt as
  data errors are left out.
- `dbt_results`: test counts of the last `dbt build` on real data (target dev, from `dbt/target/run_results.json`).

## Look

One light colour system (`app/ui.py`, `.streamlit/config.toml`): blue for the main series and for rises, orange for
the comparison, red for falls, gray for context; Vietnamese number format (1.234,5). Code: `app/logic.py` (plain
sentences and numbers, tested in `tests/test_app_logic.py`), `app/views/*.py` (one module per page), `app/ui.py`
(theme, shared pieces, cached Parquet reads).
