-- Raw rows with contract types, one row per (symbol, trade_date): the newest ingested_at wins.
with raw as (
    select
        upper(trim(cast(symbol as varchar)))  as symbol,
        cast(trade_date as date)              as trade_date,
        cast(open as double)                  as open,
        cast(high as double)                  as high,
        cast(low as double)                   as low,
        cast(close as double)                 as close,
        cast(volume as bigint)                as volume,
        cast(is_adjusted as boolean)          as is_adjusted,
        cast(source as varchar)               as source,
        cast(ingested_at as timestamptz)      as ingested_at
    from {{ raw_relation('daily_prices') }}
    where symbol is not null and trade_date is not null
    {%- if var('raw_max_date', none) %}
      -- testing only: pretend later rows do not exist yet (scripts/check_incremental.py)
      and cast(trade_date as date) <= date '{{ var("raw_max_date") }}'
    {%- endif %}
)
select
    *,
    count(*) over (partition by symbol, trade_date) - 1 as n_duplicates_dropped
from raw
qualify row_number() over (partition by symbol, trade_date order by ingested_at desc, close) = 1
