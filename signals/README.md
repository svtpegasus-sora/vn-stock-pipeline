# signals

Tonight's T+2 signals for VN30. **Results come from past data and are not investment advice.**

```
python -m signals.tonight              # writes signals.signals_daily and view signals.signals_tonight
python -m signals.tonight --dry-run    # print only
```

Run after the day's prices are ingested (after 15:00) and `dbt build` (dbt/). It reads `marts.fct_daily_prices`,
`marts.dim_symbol`, `marts.dim_vn30_membership` and `marts.dim_trading_calendar` from `warehouse/dev.duckdb` (env
`VN_STOCK_WAREHOUSE`), trains a HistGradientBoosting model (4 threads) on every label known so far for point-in-time
VN30 (rows of symbols that were in the index on that day, former members included) and scores today's members.

How the model and rules were chosen: `backtest/reports/model_summary.md` (walk-forward by year vs rule baselines),
`nested_threshold.md` (threshold chosen per year from earlier years only), `hose_model.md` (training on liquid HOSE
stocks vs VN30-only training), `hold_rule.md` and `atr_exits.md` (holding losers longer did not help; ATR exits cut
drawdowns but did not steadily improve returns; selling at the ATC of D+2 stays the rule), `survivorship.md`
(today's list vs point-in-time membership). Overview: `backtest/reports/index.html`.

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
| is_signal | BOOLEAN | probability >= threshold and rank <= top_k (defaults 0.55 and 3) |
| ref_price | DOUBLE | Close of S, VND (adjusted) |
| atr14 | DOUBLE | Mean true range of the last 14 sessions, VND |
| take_profit | DOUBLE | ref_price + 1.5 x atr14 (reference only; see backtest/reports/atr_exits.md) |
| stop_loss | DOUBLE | ref_price - 1.0 x atr14 (reference only; ATR exits cut drawdowns but did not steadily improve returns) |
| max_entry_price | DOUBLE | Skip the buy when D opens at or above this (ceiling ref x 1.07, with 0.5% tolerance) |
| entry_date | DATE | Expected session D (next weekday; public holidays not known in advance) |
| earliest_exit_date | DATE | Expected session D+2, first ATC where the shares can be sold |
| hold_rule | VARCHAR | Plain-language rule for this row (Vietnamese): entry, exit at ATC D+2, reference levels |
| model | VARCHAR | Model id, e.g. `hgb_vn30_t2` |
| threshold | DOUBLE | Probability threshold used for is_signal |
| train_rows | BIGINT | Labelled rows used to train |
| train_until | DATE | Latest label date in the training data (always <= signal_date) |
| run_at | TIMESTAMPTZ | When the row was written (UTC) |
| disclaimer | VARCHAR | "Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư." |

## Caveats
- Survivorship bias is reduced by the VN30 membership history (contract v4) from 2014-07-28; prices start 2015.
- Out-of-sample AUC is weak (about 0.50 to 0.56 per year); the threshold was picked on the same test period.
- Adjusted prices: the ceiling check and reference levels are approximate.
