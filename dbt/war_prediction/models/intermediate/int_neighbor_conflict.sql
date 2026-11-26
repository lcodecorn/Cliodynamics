with spine as (
    select * from {{ ref('int_country_year_spine') }}
),

neighbors as (
    select * from {{ ref('int_land_neighbors') }}
),

conflict as (
    select gwcode, year, civil_conflict
    from {{ ref('stg_ucdp__country_year') }}
)

select
    s.gwcode,
    s.year,
    count(distinct n.gwcode_b)                                            as n_land_neighbors,
    count(distinct iff(c.civil_conflict = 1, n.gwcode_b, null))           as n_neighbors_in_conflict
from spine s
left join neighbors n
    on n.gwcode_a = s.gwcode
   and n.year = s.year
left join conflict c
    on c.gwcode = n.gwcode_b
   and c.year = n.year
group by s.gwcode, s.year