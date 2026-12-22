-- WARN: sessions whose close moved beyond the HOSE 7% limit (+ tolerance). Expected for first sessions after
-- listing (20%), periods on HNX/UPCoM, and adjustment gaps; review, do not block.
{{ config(severity='warn') }}
select symbol, trade_date, prev_close, close, pct_change
from {{ ref('fct_daily_prices') }}
where is_limit_breach
