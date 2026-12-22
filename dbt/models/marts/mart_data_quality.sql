-- Data quality summary per symbol plus a '_ALL_' total row.
with s as (
    select * from {{ ref('stg_daily_prices') }}
), last_session as (
    select max(trade_date) as d, max(session_idx) as idx from {{ ref('dim_trading_calendar') }}
), per_symbol as (
    select
        symbol,
        min(trade_date)                                                  as first_date,
        max(trade_date)                                                  as last_date,
        count(*)                                                         as n_rows,
        sum(n_duplicates_dropped)                                        as n_duplicates_dropped,
        count(*) filter (where not is_on_calendar)                       as n_off_calendar,
        count(*) filter (where is_ohlc_repaired)                         as n_ohlc_repaired,
        count(*) filter (where is_zero_volume)                           as n_zero_volume,
        sum(missing_sessions_before)                                     as n_missing_sessions,
        count(*) filter (where is_limit_breach)                          as n_limit_breach,
        count(*) filter (where is_extreme_move)                          as n_extreme_move,
        count(*) filter (where open is null or raw_high is null or raw_low is null or volume is null) as n_null_ohlv,
        max(session_idx)                                                 as last_session_idx,
        count(*) filter (where not (is_ohlc_repaired or is_zero_volume or is_limit_breach or not is_on_calendar))
                                                                         as n_clean
    from s
    group by symbol
), unioned as (
    select * from per_symbol
    union all
    select
        '_ALL_', min(first_date), max(last_date), sum(n_rows), sum(n_duplicates_dropped), sum(n_off_calendar),
        sum(n_ohlc_repaired), sum(n_zero_volume), sum(n_missing_sessions), sum(n_limit_breach),
        sum(n_extreme_move), sum(n_null_ohlv), max(last_session_idx), sum(n_clean)
    from per_symbol
)
select
    u.symbol,
    coalesce(d.in_vn30, false)                       as in_vn30,
    u.first_date,
    u.last_date,
    cast(u.n_rows as bigint) as n_rows,
    cast(u.n_duplicates_dropped as bigint) as n_duplicates_dropped,
    cast(u.n_off_calendar as bigint) as n_off_calendar,
    cast(u.n_ohlc_repaired as bigint) as n_ohlc_repaired,
    cast(u.n_zero_volume as bigint) as n_zero_volume,
    cast(u.n_missing_sessions as bigint) as n_missing_sessions,
    cast(u.n_limit_breach as bigint) as n_limit_breach,
    cast(u.n_extreme_move as bigint) as n_extreme_move,
    cast(u.n_null_ohlv as bigint) as n_null_ohlv,
    (select idx from last_session) - u.last_session_idx as sessions_behind,
    u.n_clean / u.n_rows                             as share_clean
from unioned u
left join {{ ref('dim_symbol') }} d using (symbol)
