{#
    Return the lowercase column names of a relation, minus the ones in `exclude`.
    Columns are read from the warehouse at run time, so the list always matches the
    current table. During parsing (execute = false) it returns an empty list.
#}
{% macro feature_columns(relation, exclude=[]) %}
    {% if not execute %}
        {{ return([]) }}
    {% endif %}
    {% set names = [] %}
    {% for col in adapter.get_columns_in_relation(relation) %}
        {% if col.name | lower not in exclude %}
            {% do names.append(col.name | lower) %}
        {% endif %}
    {% endfor %}
    {{ return(names) }}
{% endmacro %}
