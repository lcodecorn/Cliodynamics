{#-
  Optional exact ties before ranking (dbt var cliodynamic_exact_ties, false by default).

  The cliodynamic indices rank values computed by subtraction (the dynamic change, the tertiary excess). An unchanged
  value should give an exact zero, so that countries tie; floating-point residuals (around 1e-17) break those ties
  arbitrarily and differently on each engine. With cliodynamic_exact_ties: true, the value is rounded to 12 decimals
  so ties are exact on every engine. The default reproduces the original panel's SQL (docs/warehouse_migration.md).
-#}
{% macro tie_safe(expression) -%}
  {%- if var('cliodynamic_exact_ties') -%}round({{ expression }}, 12){%- else -%}{{ expression }}{%- endif -%}
{%- endmacro %}
