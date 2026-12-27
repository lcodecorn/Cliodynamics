{#
    Components of the cliodynamic indices, long format: one row per country, year and component.
    `pressure` is oriented so that a higher value means more pressure.
    Every component has a row for every spine year (null when the data is missing), so that
    the dynamic indices can use row-based windows over consecutive years.
    Used by int_cliodynamic_indices (levels) and int_cliodynamic_indices_dynamic (changes).
#}

{{ config(materialized='table') }}

with spine as (
    select * from {{ ref('int_country_year_spine') }}
),

wide as (
    select
        s.gwcode,
        s.iso3,
        s.year,
        wi.wid_bottom50_income_share,
        w.wdi_urban_share,
        p.wpp_youth_bulge_15_29,
        w.wdi_tertiary_enrollment,
        w.wdi_gdp_pc_const_usd,
        w.wdi_youth_unemployment,
        wi.wid_top1_income_share,
        e.epr_excluded_pop_share,
        wo.weo_gov_debt_gdp,
        wo.weo_fiscal_balance_gdp,
        wo.weo_gov_revenue_gdp,
        v.vdem_political_corruption
    from spine s
    left join {{ ref('stg_wdi__country_year') }} w
        on w.iso3 = s.iso3 and w.year = s.year
    left join {{ ref('stg_wid__country_year') }} wi
        on wi.iso3 = s.iso3 and wi.year = s.year
    left join {{ ref('stg_wpp__country_year') }} p
        on p.iso3 = s.iso3 and p.year = s.year
    left join {{ ref('int_epr_country_year') }} e
        on e.gwcode = s.gwcode and e.year = s.year
    left join {{ ref('stg_weo__country_year') }} wo
        on wo.iso3 = s.iso3 and wo.year = s.year
    left join {{ ref('stg_vdem__country_year') }} v
        on v.iso3 = s.iso3 and v.year = s.year
),

-- Graduates relative to the economy: tertiary enrollment rank minus GDP per capita rank, same year.
-- Positive = more graduates than the country's income level would suggest.
tertiary as (
    select
        gwcode,
        year,
        -- tie_safe: optional exact ties (var cliodynamic_exact_ties, macros/tie_safe.sql)
        {{ tie_safe("cume_dist() over (partition by year order by wdi_tertiary_enrollment)
          - cume_dist() over (partition by year order by wdi_gdp_pc_const_usd)") }} as tertiary_excess
    from wide
    where wdi_tertiary_enrollment is not null
      and wdi_gdp_pc_const_usd is not null
),

wide_with_tertiary as (
    select w.*, t.tertiary_excess
    from wide w
    left join tertiary t
        on t.gwcode = w.gwcode
       and t.year = w.year
)

select gwcode, iso3, year, 'mmp' as index_name, 'low_bottom50_income_share' as component, -wid_bottom50_income_share as pressure from wide_with_tertiary
union all
select gwcode, iso3, year, 'mmp', 'urban_share',          wdi_urban_share           from wide_with_tertiary
union all
select gwcode, iso3, year, 'mmp', 'youth_bulge_15_29',    wpp_youth_bulge_15_29     from wide_with_tertiary
union all
select gwcode, iso3, year, 'emp', 'tertiary_excess',      tertiary_excess           from wide_with_tertiary
union all
select gwcode, iso3, year, 'emp', 'youth_unemployment',   wdi_youth_unemployment    from wide_with_tertiary
union all
select gwcode, iso3, year, 'emp', 'top1_income_share',    wid_top1_income_share     from wide_with_tertiary
union all
select gwcode, iso3, year, 'emp', 'excluded_pop_share',   epr_excluded_pop_share    from wide_with_tertiary
union all
select gwcode, iso3, year, 'sfd', 'gov_debt',             weo_gov_debt_gdp          from wide_with_tertiary
union all
select gwcode, iso3, year, 'sfd', 'fiscal_deficit',       -weo_fiscal_balance_gdp   from wide_with_tertiary
union all
select gwcode, iso3, year, 'sfd', 'low_revenue',          -weo_gov_revenue_gdp      from wide_with_tertiary
union all
select gwcode, iso3, year, 'sfd', 'political_corruption', vdem_political_corruption from wide_with_tertiary
