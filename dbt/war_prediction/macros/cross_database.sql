{#-
  Compatibility between the two warehouses this project runs on: Snowflake (the original) and DuckDB (local).

  Each macro renders the original Snowflake SQL unchanged on Snowflake (the `default__` version), and the DuckDB
  equivalent on DuckDB (the `duckdb__` version), through dbt's adapter.dispatch.

  Simple Snowflake functions (iff, try_to_number, try_to_double, try_to_date, boolor_agg, startswith) are not
  wrapped: on DuckDB they are created as
  SQL macros at the start of each run (duckdb_compat, called by on-run-start in dbt_project.yml).
-#}

{#- Snowflake functions recreated on DuckDB, with Snowflake's semantics -#}
{% macro duckdb_compat() %}
  {% if target.type == 'duckdb' %}
    {% set sql %}
      -- iff(condition, a, b)
      create or replace macro iff(condition, a, b) as case when condition then a else b end;
      -- try_to_number(x): NUMBER(38, 0) in Snowflake, so rounded to an integer; null if not a number
      create or replace macro try_to_number(x) as try_cast(round(try_cast(trim(x::varchar) as double)) as bigint);
      -- try_to_double(x), try_to_date(x): null when the text is not a number or a date
      create or replace macro try_to_double(x) as try_cast(trim(x::varchar) as double);
      create or replace macro try_to_date(x) as try_cast(trim(x::varchar) as date);
      -- boolor_agg(x): true if any value is true
      create or replace macro boolor_agg(x) as bool_or(x);
      -- startswith(text, prefix)
      create or replace macro startswith(s, prefix) as starts_with(s, prefix);
    {% endset %}
    {% do run_query(sql) %}
  {% endif %}
{% endmacro %}


{#- One row per element of a comma-separated column, joined laterally: `from t c, {{ split_to_rows('c.col', 'f') }}`.
    Each element is in `f.value`. -#}
{% macro split_to_rows(column, alias) %}
  {{ return(adapter.dispatch('split_to_rows')(column, alias)) }}
{% endmacro %}

{% macro default__split_to_rows(column, alias) -%}
  lateral flatten(input => split({{ column }}, ',')) {{ alias }}
{%- endmacro %}

{% macro duckdb__split_to_rows(column, alias) -%}
  unnest(string_split({{ column }}, ',')) as {{ alias }}(value)
{%- endmacro %}


{#- Distinct values joined with a separator, in alphabetical order -#}
{% macro string_agg_distinct(column, separator) %}
  {{ return(adapter.dispatch('string_agg_distinct')(column, separator)) }}
{% endmacro %}

{% macro default__string_agg_distinct(column, separator) -%}
  listagg(distinct {{ column }}, {{ separator }}) within group (order by {{ column }})
{%- endmacro %}

{% macro duckdb__string_agg_distinct(column, separator) -%}
  string_agg(distinct {{ column }}, {{ separator }} order by {{ column }})
{%- endmacro %}


{#- Replace every match of a pattern (Snowflake's regexp_replace does; DuckDB's replaces the first unless 'g') -#}
{% macro replace_all(column, pattern, replacement) %}
  {{ return(adapter.dispatch('replace_all')(column, pattern, replacement)) }}
{% endmacro %}

{% macro default__replace_all(column, pattern, replacement) -%}
  regexp_replace({{ column }}, {{ pattern }}, {{ replacement }})
{%- endmacro %}

{% macro duckdb__replace_all(column, pattern, replacement) -%}
  regexp_replace({{ column }}, {{ pattern }}, {{ replacement }}, 'g')
{%- endmacro %}


{#- A column `year` with the years first_year .. first_year + count - 1 -#}
{% macro year_series(first_year, count) %}
  {{ return(adapter.dispatch('year_series')(first_year, count)) }}
{% endmacro %}

{% macro default__year_series(first_year, count) -%}
  select {{ first_year - 1 }} + row_number() over (order by seq4()) as year
    from table(generator(rowcount => {{ count }}))
{%- endmacro %}

{% macro duckdb__year_series(first_year, count) -%}
  select range::int as year from range({{ first_year }}, {{ first_year + count }})
{%- endmacro %}
