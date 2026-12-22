-- Typed, de-duplicated daily prices with data-quality flags (see docs/data-sources.md for the quirks).
-- OHLC is repaired so that low <= min(open, close) and high >= max(open, close); the raw values are kept.
with base as (
    select * from {{ ref('base_daily_prices') }}
), cal as (
    select trade_date, is_session,
           case when is_session then row_number() over (partition by is_session order by trade_date) end
               as session_idx
    from {{ ref('stg_trading_calendar') }}
), joined as (
    select
        b.*,
        coalesce(c.is_session, false) as is_on_calendar,
        c.session_idx
    from base b
    left join cal c using (trade_date)
), w as (
    select
        *,
        lag(trade_date)  over s as prev_trade_date,
        lag(session_idx) over s as prev_session_idx,
        lag(close)       over s as prev_close
    from joined
    window s as (partition by symbol, is_on_calendar order by trade_date)
)
select
    symbol,
    trade_date,
    open,
    greatest(high, open, close)                    as high,
    least(low, open, close)                        as low,
    close,
    volume,
    is_adjusted,
    source,
    ingested_at,
    high                                           as raw_high,
    low                                            as raw_low,
    n_duplicates_dropped,
    is_on_calendar,
    session_idx,
    prev_trade_date,
    prev_close,
    case when is_on_calendar and prev_session_idx is not null
         then session_idx - prev_session_idx - 1 else 0 end                  as missing_sessions_before,
    close / nullif(prev_close, 0) - 1                                        as pct_change,
    (high < greatest(open, close) or low > least(open, close))
        or high is null or low is null or open is null                       as is_ohlc_repaired,
    coalesce(volume, 0) = 0                                                  as is_zero_volume,
    coalesce(abs(close / nullif(prev_close, 0) - 1)
             > {{ var('hose_price_limit') }} + {{ var('price_limit_tolerance') }}, false) as is_limit_breach,
    -- beyond even the 20% first-session limit: likely a bad print or an adjustment gap; backtest skips these
    coalesce(abs(close / nullif(prev_close, 0) - 1) > 0.3, false)            as is_extreme_move
from w
