with age as (
    select * from {{ source('wpp', 'raw_wpp_population_by_age') }}
),

indicators as (
    select * from {{ source('wpp', 'raw_wpp_demographic_indicators') }}
),

age_wide as (
    select
        iso3_code                                                   as iso3,
        time::int                                                   as year,
        sum(iff(agegrpstart::int between 15 and 20, poptotal, 0))   as pop_15_24,
        sum(iff(agegrpstart::int between 15 and 25, poptotal, 0))   as pop_15_29,
        sum(iff(agegrpstart::int >= 15, poptotal, 0))               as pop_15_plus
    from age
    group by 1, 2
)

select
    a.iso3,
    a.year,
    a.pop_15_24 / nullif(a.pop_15_plus, 0)   as wpp_youth_bulge_15_24,
    a.pop_15_29 / nullif(a.pop_15_plus, 0)   as wpp_youth_bulge_15_29,
    i.medianagepop::double                    as wpp_median_age,
    i.popgrowthrate::double                   as wpp_pop_growth,
    i.tfr::double                             as wpp_fertility_rate,
    i.lex::double                             as wpp_life_expectancy,
    i.netmigrations::double                   as wpp_net_migration_thousands,
    a.year > 2023                            as wpp_is_projection   -- WPP 2024: estimates end in 2023
from age_wide a
left join indicators i
    on i.iso3_code = a.iso3
   and i.time::int = a.year