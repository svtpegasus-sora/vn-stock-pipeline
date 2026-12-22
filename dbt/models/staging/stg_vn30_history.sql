-- VN30 membership periods (contract v4). Member on day d when valid_from <= d and (valid_to is null or d < valid_to).
select
    upper(trim(cast(symbol as varchar))) as symbol,
    cast(valid_from as date)             as valid_from,
    cast(valid_to as date)               as valid_to,
    cast(added_kind as varchar)          as added_kind,
    cast(added_by_news as bigint)        as added_by_news,
    cast(removed_by_news as bigint)      as removed_by_news
from {{ raw_relation('vn30_history') }}
