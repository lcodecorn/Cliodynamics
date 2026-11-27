-- One row per country and year with an interstate armed conflict (UCDP type 2) on its territory,
-- naming the states on each side. The country is assigned by location (gwno_loc), the same rule
-- as interstate_conflict_t in fct_country_year_panel, so the two always agree.
-- Read by the history page of the Streamlit app (map tooltip and country profile).

with interstate as (
    select
        c.conflict_id,
        c.year,
        c.intensity_level,
        -- "Government of Russia (Soviet Union)" vs "Government of Ukraine" -> "Russia (Soviet Union) vs Ukraine"
        regexp_replace(c.side_a, 'Government of ', '') || ' vs ' || regexp_replace(c.side_b, 'Government of ', '')
            as sides,
        try_to_number(trim(f.value::string)) as gwcode
    from {{ ref('stg_ucdp__conflict_year') }} c,
         lateral flatten(input => split(c.gwno_loc, ',')) f
    where c.type_of_conflict = 2
)

select
    s.iso3,
    i.gwcode,
    i.year,
    count(distinct i.conflict_id)                                     as n_interstate_conflicts,
    max(iff(i.intensity_level = 2, 1, 0))                             as interstate_war_1000,
    listagg(distinct i.sides, '; ') within group (order by i.sides)   as interstate_conflicts
from interstate i
join {{ ref('int_country_year_spine') }} s
    on s.gwcode = i.gwcode
   and s.year = i.year
group by s.iso3, i.gwcode, i.year
