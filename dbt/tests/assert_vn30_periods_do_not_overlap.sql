-- A symbol's membership periods never overlap.
select a.symbol, a.valid_from, b.valid_from as other_from
from {{ ref('dim_vn30_membership') }} a
join {{ ref('dim_vn30_membership') }} b
  on a.symbol = b.symbol and a.valid_from < b.valid_from
 and (a.valid_to is null or a.valid_to > b.valid_from)
