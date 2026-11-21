with spine as (
    select * from {{ ref('int_country_year_spine') }}
),

countries as (
    select * from {{ ref('dim_country') }}
),

ucdp as (
    select * from {{ ref('stg_ucdp__country_year') }}
),

joined as (
    select
        s.iso3,
        s.gwcode,
        s.year,
        c.country_name,
        c.region,
        coalesce(u.civil_conflict, 0)       as conflict_t,
        coalesce(u.civil_war, 0)            as civil_war_t,
        coalesce(u.n_civil_conflicts, 0)    as n_civil_conflicts_t,
        coalesce(u.interstate_conflict, 0)  as interstate_conflict_t
    from spine s
    join countries c
        on c.gwcode = s.gwcode
    left join ucdp u
        on u.gwcode = s.gwcode
       and u.year = s.year
)

select
    *,
    lead(conflict_t) over (partition by iso3 order by year) as conflict_incidence_t1
from joined