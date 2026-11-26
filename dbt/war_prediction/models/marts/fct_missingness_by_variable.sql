-- One row per panel variable and year: how many countries have a value.
select
    variable,
    source,
    year,
    count(*)                                    as n_countries,
    count_if(is_present)                        as n_present,
    round(count_if(is_present) / count(*), 3)   as share_present
from {{ ref('int_panel_presence') }}
group by variable, source, year
