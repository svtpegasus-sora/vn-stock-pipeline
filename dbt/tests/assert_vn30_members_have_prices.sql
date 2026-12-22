-- WARN: every VN30 member has prices for its membership period (needed to backtest without survivorship bias).
-- Periods are compared from the first session of the price data on (prices start 2015-01-05, the history 2014-07-28).
{{ config(severity='warn') }}
with start as (select min(trade_date) as d from {{ ref('dim_trading_calendar') }})
select m.symbol, m.valid_from, m.valid_to, m.first_price_date, m.last_price_date
from {{ ref('dim_vn30_membership') }} m, start
where m.first_price_date is null
   or m.first_price_date > greatest(m.valid_from, start.d) + interval 30 day
   or (m.valid_to is not null and m.valid_to > start.d and m.last_price_date < m.valid_to - interval 1 day)
