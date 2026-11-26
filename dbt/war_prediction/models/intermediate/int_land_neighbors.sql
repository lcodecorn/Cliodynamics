with dyads as (
    select gwcode_a, gwcode_b, year
    from {{ ref('stg_cow__contiguity') }}
    where contiguity_type = 1
),

coverage as (
    select max(year) as max_year from dyads
),

spine as (
    select * from {{ ref('int_country_year_spine') }}
),

carried_forward as (
    -- years after COW coverage: reuse the last observed borders,
    -- only while both states still exist
    select d.gwcode_a, d.gwcode_b, s.year
    from dyads d
    cross join coverage c
    join spine s
        on s.gwcode = d.gwcode_a
       and s.year > c.max_year
    join spine s2
        on s2.gwcode = d.gwcode_b
       and s2.year = s.year
    where d.year = c.max_year
)

select gwcode_a, gwcode_b, year, false as is_carried_forward from dyads
union all
select gwcode_a, gwcode_b, year, true  as is_carried_forward from carried_forward