with conflicts as (
    -- every civil-conflict country-year since 1946, mapped to iso3
    select d.iso3, u.year
    from {{ ref('stg_ucdp__country_year') }} u
    join {{ ref('dim_country') }} d
        on d.gwcode = u.gwcode
    where u.civil_conflict = 1
),

spine as (
    select * from {{ ref('int_country_year_spine') }}
),

countries as (
    select * from {{ ref('dim_country') }}
),

history as (
    select
        s.iso3,
        s.gwcode,
        s.year,
        max(c.year)            as last_conflict_year,
        count(distinct c.year) as n_conflict_years_since_1946
    from spine s
    left join conflicts c
        on c.iso3 = s.iso3
       and c.year <= s.year
    group by s.iso3, s.gwcode, s.year
)

select
    h.iso3,
    h.year,
    h.last_conflict_year,
    h.n_conflict_years_since_1946,
    h.last_conflict_year is null as no_conflict_since_1946,
    case
        when h.last_conflict_year is not null then h.year - h.last_conflict_year
        else h.year - greatest(1946, k.first_year)   -- censored: peace since 1946 or independence
    end as years_since_conflict
from history h
join countries k
    on k.gwcode = h.gwcode