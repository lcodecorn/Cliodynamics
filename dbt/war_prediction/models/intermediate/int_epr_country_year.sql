with groups as (
    select * from {{ ref('stg_epr__group_period') }}
),

coverage as (
    select max(to_year) as max_year from groups
),

spine as (
    select * from {{ ref('int_country_year_spine') }}
),

group_years as (
    select
        s.gwcode,
        s.year,
        g.group_id,
        g.group_size,
        g.status,
        s.year > c.max_year as is_carried_forward
    from spine s
    cross join coverage c
    join groups g
        on g.gwcode = s.gwcode
       and least(s.year, c.max_year) between g.from_year and g.to_year
)

select
    gwcode,
    year,
    count(distinct iff(status <> 'IRRELEVANT', group_id, null))                                       as epr_n_relevant_groups,
    count(distinct iff(status in ('POWERLESS', 'DISCRIMINATED', 'SELF-EXCLUSION'), group_id, null))   as epr_n_excluded_groups,
    coalesce(sum(iff(status in ('POWERLESS', 'DISCRIMINATED', 'SELF-EXCLUSION'), group_size, 0)), 0)  as epr_excluded_pop_share,
    coalesce(sum(iff(status = 'DISCRIMINATED', group_size, 0)), 0)                                    as epr_discriminated_pop_share,
    coalesce(max(iff(status in ('POWERLESS', 'DISCRIMINATED', 'SELF-EXCLUSION'), group_size, null)), 0) as epr_largest_excluded_group,
    boolor_agg(status in ('MONOPOLY', 'DOMINANT'))                                                   as epr_monopoly_or_dominant,
    boolor_agg(status = 'STATE COLLAPSE')                                                            as epr_state_collapse,
    boolor_agg(is_carried_forward)                                                                   as epr_is_carried_forward
from group_years
group by gwcode, year