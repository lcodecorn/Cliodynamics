with years as (
    -- panel_start_year (dbt_project.yml) to 2049; trimmed below to each state's existence and UCDP's coverage
    {{ year_series(var('panel_start_year'), 2050 - var('panel_start_year')) }}
),

ucdp_coverage as (
    select max(year) as max_year
    from {{ ref('stg_ucdp__conflict_year') }}
)

select
    c.gwcode,
    c.iso3,
    y.year
from {{ ref('dim_country') }} c
join years y
    on y.year between c.first_year and c.last_year
cross join ucdp_coverage u
where y.year <= u.max_year