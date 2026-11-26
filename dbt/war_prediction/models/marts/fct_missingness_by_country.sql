-- One row per country and panel variable: how many of the country's panel years have a value.
select
    iso3,
    max_by(country_name, year)                  as country_name,   -- latest name (SRB: Yugoslavia -> Serbia)
    max_by(region, year)                        as region,
    variable,
    source,
    count(*)                                    as n_years,
    count_if(is_present)                        as n_present,
    round(count_if(is_present) / count(*), 3)   as share_present,
    min(iff(is_present, year, null))            as first_year_present,
    max(iff(is_present, year, null))            as last_year_present
from {{ ref('int_panel_presence') }}
group by iso3, variable, source
