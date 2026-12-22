{# Raw input: the Parquet source (raw_mode = parquet) or the sample seed (raw_mode = seed). #}
{% macro raw_relation(name) -%}
    {%- if var('raw_mode') == 'seed' -%}
        {{ ref('sample_' ~ name) }}
    {%- else -%}
        {{ source('raw', name) }}
    {%- endif -%}
{%- endmacro %}
