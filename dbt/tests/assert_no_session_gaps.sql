-- WARN: market sessions missing for a symbol between two of its rows (suspensions or source gaps).
{{ config(severity='warn') }}
select symbol, trade_date, missing_sessions_before
from {{ ref('fct_daily_prices') }}
where missing_sessions_before > 0
