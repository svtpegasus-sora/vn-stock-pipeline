-- One row per symbol and market session (off-calendar rows dropped). Prices are adjusted, VND.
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
from {{ ref('stg_daily_prices') }}
where is_on_calendar
