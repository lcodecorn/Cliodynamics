with exploded as (
    select
        c.conflict_id,
        c.year,
        c.type_of_conflict,
        c.intensity_level,
        try_to_number(trim(f.value::string)) as gwcode
    from {{ ref('stg_ucdp__conflict_year') }} c,
         lateral flatten(input => split(c.gwno_loc, ',')) f
)

select
    gwcode,
    year,
    max(iff(type_of_conflict in (3, 4), 1, 0))                          as civil_conflict,
    max(iff(type_of_conflict in (3, 4) and intensity_level = 2, 1, 0))  as civil_war,
    count(distinct iff(type_of_conflict in (3, 4), conflict_id, null))  as n_civil_conflicts,
    max(iff(type_of_conflict = 2, 1, 0))                                as interstate_conflict
from exploded
group by gwcode, year