{# Rows where the expression is false fail. Nulls pass (check them with not_null). #}
{% test expression_is_true(model, expression, column_name=none, where_clause=none) %}
select * from {{ model }}
where not ({{ expression }})
{% if where_clause %} and ({{ where_clause }}){% endif %}
{% endtest %}
