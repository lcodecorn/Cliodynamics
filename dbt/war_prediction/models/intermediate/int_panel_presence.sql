{{ config(materialized='table') }}

{#
    One row per country, year and panel variable, with a flag saying whether the value is present.
    The list of variables is read from fct_country_year_panel at run time (macro feature_columns),
    so new features are included automatically.
#}

{% set id_cols = ['iso3', 'gwcode', 'year', 'country_name', 'region'] %}
{% set variables = feature_columns(ref('fct_country_year_panel'), exclude=id_cols) %}

with panel as (
    select * from {{ ref('fct_country_year_panel') }}
),

long as (
    {% for v in variables %}
    select
        iso3,
        country_name,
        region,
        year,
        '{{ v }}'            as variable,
        {{ v }} is not null  as is_present
    from panel
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
)

select
    iso3,
    country_name,
    region,
    year,
    variable,
    case
        when startswith(variable, 'vdem_') then 'V-Dem'
        when startswith(variable, 'wdi_')  then 'WDI'
        when startswith(variable, 'wpp_')  then 'UN WPP'
        when startswith(variable, 'epr_')  then 'EPR'
        when startswith(variable, 'wid_')  then 'WID'
        when startswith(variable, 'weo_')  then 'IMF WEO'
        when startswith(variable, 'clio_') then 'Cliodynamic indices'
        when variable in ('n_land_neighbors', 'n_neighbors_in_conflict',
                          'any_neighbor_in_conflict', 'share_neighbors_in_conflict') then 'COW contiguity'
        else 'UCDP'
    end as source,
    is_present
from long
