with years as (
    select 1989 + row_number() over (order by seq4()) as year
    from table(generator(rowcount => 60))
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