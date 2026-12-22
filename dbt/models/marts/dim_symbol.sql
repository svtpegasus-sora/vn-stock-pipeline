-- One row per symbol seen in the price data, with history range and current universe membership.
with p as (
    select
        symbol,
        min(trade_date)                                  as first_date,
        max(trade_date)                                  as last_date,
        count(*)                                         as n_sessions,
        sum(missing_sessions_before)                     as n_missing_sessions,
        arg_max(close, trade_date)                       as last_close,
        arg_max(source, trade_date)                      as last_source
    from {{ ref('fct_daily_prices') }}
    group by symbol
), u as (
    select
        symbol,
        bool_or(grp = 'VN30') as in_vn30,
        bool_or(grp = 'HOSE') as in_hose,
        max(as_of)            as universe_as_of
    from {{ ref('stg_universe') }}
    group by symbol
)
select
    p.*,
    coalesce(u.in_vn30, false) as in_vn30,
    coalesce(u.in_hose, false) as in_hose,
    u.universe_as_of,
    h.symbol is not null       as ever_in_vn30
from p
left join u using (symbol)
left join (select distinct symbol from {{ ref('stg_vn30_history') }}) h using (symbol)
