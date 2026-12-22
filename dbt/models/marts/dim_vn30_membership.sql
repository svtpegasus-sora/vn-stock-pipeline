-- VN30 membership periods with the market sessions they cover. Point-in-time universe for backtests:
-- a symbol counts as VN30 on session d when valid_from <= d < coalesce(valid_to, infinity).
with h as (
    select * from {{ ref('stg_vn30_history') }}
), cal as (
    select trade_date from {{ ref('dim_trading_calendar') }}
), px as (
    select symbol, min(trade_date) as first_price_date, max(trade_date) as last_price_date
    from {{ ref('fct_daily_prices') }}
    group by symbol
)
select
    h.symbol,
    h.valid_from,
    h.valid_to,
    h.valid_to is null                                                as is_current,
    h.added_kind,
    h.added_by_news,
    h.removed_by_news,
    (select count(*) from cal
      where cal.trade_date >= h.valid_from
        and (h.valid_to is null or cal.trade_date < h.valid_to))      as n_sessions,
    px.first_price_date,
    px.last_price_date
from h
left join px using (symbol)
