{#
    Cliodynamic indices, DYNAMIC version: how fast pressure is rising in a country compared with
    its own recent past, ranked against other countries in the same year.

    Each oriented component is replaced by its change:
        value in year t  minus  average of the country's values in t-5 .. t-1
    with at least 3 past values required (otherwise null). Positive = pressure rising.
    The changes then go through the same ranking and combination as the level version
    (macro cliodynamic_index). Only past and same-year data is used.
#}

with components as (
    select * from {{ ref('int_cliodynamic_components') }}
),

changes as (
    select
        gwcode,
        year,
        index_name,
        component,
        -- tie_safe: optional exact ties (var cliodynamic_exact_ties, macros/tie_safe.sql)
        {{ tie_safe("pressure - avg(pressure) over (
            partition by iso3, component order by year
            rows between 5 preceding and 1 preceding
        )") }} as change,
        count(pressure) over (
            partition by iso3, component order by year
            rows between 5 preceding and 1 preceding
        ) as n_past
    from components
),

dynamic_components as (
    select
        gwcode,
        year,
        index_name,
        component,
        iff(n_past >= 3, change, null) as pressure
    from changes
),

{{ cliodynamic_index('dynamic_components', 'clio_dyn') }}
