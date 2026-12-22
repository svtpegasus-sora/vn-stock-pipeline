-- Current index memberships (VN30, HOSE). Survivorship bias: today's lists are applied to the past.
select distinct
    upper(trim(cast(symbol as varchar))) as symbol,
    upper(trim(cast(grp as varchar)))    as grp,
    cast(as_of as date)                  as as_of
from {{ raw_relation('universe') }}
