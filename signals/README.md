# signals

Tonight's T+2 signals for VN30. **Results come from past data and are not investment advice.**

```
python -m signals.tonight                    # defaults: --train hose, --threshold nested; writes signals.signals_daily + view
python -m signals.tonight --train vn30       # learn on point-in-time VN30 rows only (configuration before 22/12/2026)
python -m signals.tonight --threshold 0.55   # fixed threshold instead
python -m signals.tonight --dry-run          # print only
```

## Daily run (for the scheduler, Phiên 1)

Run from the repository root, with the project `.venv`, after the day's prices are ingested (after 15:00), in order,
stopping at the first non-zero exit code:

```
cd dbt && dbt build && cd ..      # DBT_PROFILES_DIR=dbt (dbt/profiles.yml), target dev, writes warehouse/dev.duckdb
python -m signals.tonight         # about 20 s on 4 threads; reads the marts, writes signals.signals_daily
python -m app.export              # a few seconds; refreshes the dashboard extract (warehouse/dashboard/*.parquet)
```

`dbt build` must finish before `signals.tonight` (both open `warehouse/dev.duckdb`; DuckDB allows one writer).
The dashboard never opens the warehouse (it reads the extract), so it can stay open during the run.
`signals.tonight` exits non-zero if the last session has no rows. Warnings from dbt tests (`severity: warn`) are
expected and do not fail the build. Backtest reports are not part of the daily run (`python -m backtest.refresh`,
about 3 minutes, when wanted).

Training set (default since 22/12/2026, Sora approved Đề xuất 7): **liquid HOSE**. Rows of HOSE stocks with a 20-session
mean traded value of at least 10 billion VND, price at least 5,000 and no zero-volume session; market features over
the same set; only today's VN30 members are scored. Chosen by a rule fixed before the comparison
(`backtest/reports/tonight_config.md`): with the nested threshold on point-in-time VN30 from 2019, training on liquid
HOSE gave +1.14% per trade after costs (220 trades, max drawdown -13%, CAGR 4.5%) vs +0.29% (206 trades, -18%, 0.9%)
for VN30-only training. ATR exits chosen per year cut the drawdown further (-6%) but lowered CAGR (2.8%), so selling
at the ATC of D+2 stays the rule. Most trades fall in 2019-2022; from 2023 the threshold is high and signals are rare.

Threshold (default since 22/12/2026, Sora's choice): **nested**. Each run fits the same yearly walk-forward as the
backtest, backtests every candidate threshold (0.45 to 0.75, top 3 per day) on the out-of-sample trades already
closed before the signal date, and keeps the one with the best mean net return per trade (at least 100 trades).
In the point-in-time VN30 backtest this procedure gave +0.29% per trade after costs from 2019 (206 trades, max
drawdown -18%), while a fixed 0.55 gave -0.09% (`backtest/reports/survivorship.md`). Expect few signals: on
22/12/2026 the threshold was 0.75 (HOSE training) and no symbol reached it.

It reads `marts.fct_daily_prices`, `marts.dim_symbol`, `marts.dim_vn30_membership` and `marts.dim_trading_calendar`
from `warehouse/dev.duckdb` (env `VN_STOCK_WAREHOUSE`), trains a HistGradientBoosting model (4 threads) on every label
known so far and scores today's VN30 members.

How the model and rules were chosen: `backtest/reports/model_summary.md` (walk-forward by year vs rule baselines),
`nested_threshold.md` (threshold chosen per year from earlier years only), `hose_model.md` (training on liquid HOSE
stocks vs VN30-only training), `hold_rule.md` and `atr_exits.md` (holding losers longer did not help; ATR exits cut
drawdowns but did not steadily improve returns; selling at the ATC of D+2 stays the rule), `survivorship.md`
(today's list vs point-in-time membership), `tonight_config.md` (this script's configuration). Overview: `backtest/reports/index.html`.

## Trading convention
- Signal date S: features use data up to and including the close of S.
- Entry D = next session after S, at the open. Skip if the open is at or near the ceiling (`max_entry_price`).
- Shares arrive on the afternoon of D+2: sell at the ATC of D+2, whether winning or losing.
- Costs used in training labels: fee 0.15% per side, sales tax 0.1%.

## Table `signals.signals_daily`
One row per (signal_date, symbol): every VN30 symbol with a row on S is scored, `is_signal` marks the picks.
A rerun for the same signal_date replaces that date; older dates are kept. View `signals.signals_tonight` holds the
rows of the latest signal_date ordered by rank (the Streamlit app reads this name, see `app/queries.py`).

| Column | Type | Meaning |
|---|---|---|
| signal_date | DATE | Last session in the data (S); features use data up to its close |
| symbol | VARCHAR | Ticker |
| rank | INTEGER | 1 = highest probability that day |
| probability | DOUBLE | Model probability that the trade (buy open D, sell ATC D+2) is profitable after fees and tax |
| is_signal | BOOLEAN | probability >= threshold and rank <= top_k (default top_k 3) |
| ref_price | DOUBLE | Close of S, VND (adjusted) |
| atr14 | DOUBLE | Mean true range of the last 14 sessions, VND |
| take_profit | DOUBLE | ref_price + 1.5 x atr14 (reference only; see backtest/reports/atr_exits.md) |
| stop_loss | DOUBLE | ref_price - 1.0 x atr14 (reference only; ATR exits cut drawdowns but did not steadily improve returns) |
| max_entry_price | DOUBLE | Skip the buy when D opens at or above this (ceiling ref x 1.07, with 0.5% tolerance) |
| entry_date | DATE | Expected session D (next weekday; public holidays not known in advance) |
| earliest_exit_date | DATE | Expected session D+2, first ATC where the shares can be sold |
| hold_rule | VARCHAR | Plain-language rule for this row (Vietnamese): entry, exit at ATC D+2, reference levels |
| model | VARCHAR | Model id: `hgb_hose_liquid_t2` (default) or `hgb_vn30_t2` |
| threshold | DOUBLE | Probability threshold used for is_signal |
| threshold_method | VARCHAR | `nested: ...` (chosen from closed out-of-sample trades) or `fixed`; null on rows written before 22/12/2026 |
| train_rows | BIGINT | Labelled rows used to train |
| train_until | DATE | Latest label date in the training data (always <= signal_date) |
| run_at | TIMESTAMPTZ | When the row was written (UTC) |
| disclaimer | VARCHAR | "Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư." |

## Caveats
- Survivorship bias is reduced by the VN30 membership history (contract v4) from 2014-07-28; prices start 2015.
- Out-of-sample AUC is weak (about 0.50 to 0.56 per year); the edge after costs is thin and uneven across years.
- Adjusted prices: the ceiling check and reference levels are approximate.
