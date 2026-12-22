-- One row per symbol and market session (off-calendar rows dropped). Prices are adjusted, VND.
-- Incremental: a run reprocesses, per symbol, rows after the last loaded session and rows written after the
-- newest ingested_at already loaded (whole histories that the downloader rewrote after a corporate action).
-- Rows deleted upstream are not removed: run with --full-refresh after such a change.
{{ config(
    materialized='incremental',
    unique_key=['symbol', 'trade_date'],
    incremental_strategy='delete+insert',
    on_schema_change='fail'
) }}
select
    symbol,
    trade_date,
    session_idx,
    open,
    high,
    low,
    close,
    volume,
    prev_close,
    pct_change,
    missing_sessions_before,
    is_ohlc_repaired,
    is_zero_volume,
    is_limit_breach,
    is_extreme_move,
    is_adjusted,
    source,
    ingested_at
from {{ ref('stg_daily_prices') }} s
{%- if is_incremental() %}
left join (
    select symbol, max(ingested_at) as max_ingested_at, max(trade_date) as max_trade_date
    from {{ this }}
    group by symbol
) t using (symbol)
{%- endif %}
where is_on_calendar
{%- if is_incremental() %}
  and (t.symbol is null or s.ingested_at > t.max_ingested_at or s.trade_date > t.max_trade_date)
{%- endif %}
