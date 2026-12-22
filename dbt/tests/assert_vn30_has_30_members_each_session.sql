-- Every market session covered by the membership history has exactly the expected number of members
-- (30; 3 in the sample seed). Sessions before the first period are not covered.
{% set expected = 3 if var('raw_mode') == 'seed' else 30 %}
with cal as (
    select trade_date from {{ ref('dim_trading_calendar') }}
    where trade_date >= (select min(valid_from) from {{ ref('dim_vn30_membership') }})
)
select c.trade_date, count(m.symbol) as n_members
from cal c
left join {{ ref('dim_vn30_membership') }} m
  on c.trade_date >= m.valid_from and (m.valid_to is null or c.trade_date < m.valid_to)
group by c.trade_date
having count(m.symbol) <> {{ expected }}
