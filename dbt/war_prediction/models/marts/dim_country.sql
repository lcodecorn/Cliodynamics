select
    gwcode::int         as gwcode,
    iso3::varchar       as iso3,
    country_name,
    region,
    un_m49::int         as un_m49,
    start_date::date    as start_date,
    end_date::date      as end_date,
    first_year::int     as first_year,
    last_year::int      as last_year,
    last_year = 9999    as is_current
from {{ ref('country_crosswalk') }}
-- states that exist in the panel's first year or later (the seed lists every state since 1946)
where last_year::int >= {{ var('panel_start_year') }}