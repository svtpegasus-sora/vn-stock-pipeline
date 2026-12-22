-- Market sessions derived from the data (see stg_trading_calendar), with the sessions T+1..T+3 used for
-- settlement: shares bought on D arrive on the afternoon of D+2.
with s as (
    select trade_date, n_symbols_traded, n_symbols_listed
    from {{ ref('stg_trading_calendar') }}
    where is_session
)
select
    trade_date,
    row_number() over w                        as session_idx,
    year(trade_date)                           as year,
    quarter(trade_date)                        as quarter,
    month(trade_date)                          as month,
    isodow(trade_date)                         as iso_weekday,
    lag(trade_date) over w                     as prev_session,
    lead(trade_date, 1) over w                 as next_session_1,
    lead(trade_date, 2) over w                 as next_session_2,
    lead(trade_date, 3) over w                 as next_session_3,
    n_symbols_traded,
    n_symbols_listed
from s
window w as (order by trade_date)
