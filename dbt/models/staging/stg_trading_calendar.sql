-- Candidate dates = every date with at least one row. A date is a market session when at least
-- var('calendar_min_share') of the symbols listed at that time (first..last row) have a row on it.
-- This drops dates only a few symbols have, e.g. 23-24/01/2018 (only symbols then on HNX/UPCoM).
with listing as (
    select symbol, min(trade_date) as first_date, max(trade_date) as last_date
    from {{ ref('base_daily_prices') }}
    group by symbol
), traded as (
    select trade_date, count(*) as n_symbols_traded
    from {{ ref('base_daily_prices') }}
    group by trade_date
), listed as (
    select t.trade_date, count(l.symbol) as n_symbols_listed
    from traded t
    join listing l on t.trade_date between l.first_date and l.last_date
    group by t.trade_date
)
select
    t.trade_date,
    t.n_symbols_traded,
    l.n_symbols_listed,
    t.n_symbols_traded >= {{ var('calendar_min_share') }} * l.n_symbols_listed as is_session
from traded t
join listed l using (trade_date)
