-- WARN: symbols in today's VN30 list whose last row is older than the last market session.
{{ config(severity='warn') }}
select s.symbol, s.last_date, c.last_session
from {{ ref('dim_symbol') }} s
cross join (select max(trade_date) as last_session from {{ ref('dim_trading_calendar') }}) c
where s.in_vn30 and s.last_date < c.last_session
