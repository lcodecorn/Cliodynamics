{#
    Composite indices inspired by Turchin's Political Stress Index (PSI = MMP x EMP x SFD).

    1. Each component is oriented so that a higher value means more pressure.
    2. It is turned into a percentile rank among countries in the same year (cume_dist, 0 to 1).
       Ranks use only same-year data, so no information from later years leaks in.
    3. A sub-index is the geometric mean of its component ranks (at least 2 components required).
    4. PSI is the product of the three sub-indices.
#}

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
        cume_dist() over (partition by year order by wdi_tertiary_enrollment)
          - cume_dist() over (partition by year order by wdi_gdp_pc_const_usd) as tertiary_excess
    from wide
    where wdi_tertiary_enrollment is not null
      and wdi_gdp_pc_const_usd is not null
),

-- One row per country, year and component; "pressure" is oriented so that higher = more pressure
components as (
    select gwcode, year, 'mmp' as index_name, 'low_bottom50_income_share' as component, -wid_bottom50_income_share as pressure from wide
    union all
    select gwcode, year, 'mmp', 'urban_share',          wdi_urban_share          from wide
    union all
    select gwcode, year, 'mmp', 'youth_bulge_15_29',    wpp_youth_bulge_15_29    from wide
    union all
    select gwcode, year, 'emp', 'tertiary_excess',      tertiary_excess          from tertiary
    union all
    select gwcode, year, 'emp', 'youth_unemployment',   wdi_youth_unemployment   from wide
    union all
    select gwcode, year, 'emp', 'top1_income_share',    wid_top1_income_share    from wide
    union all
    select gwcode, year, 'emp', 'excluded_pop_share',   epr_excluded_pop_share   from wide
    union all
    select gwcode, year, 'sfd', 'gov_debt',             weo_gov_debt_gdp         from wide
    union all
    select gwcode, year, 'sfd', 'fiscal_deficit',       -weo_fiscal_balance_gdp  from wide
    union all
    select gwcode, year, 'sfd', 'low_revenue',          -weo_gov_revenue_gdp     from wide
    union all
    select gwcode, year, 'sfd', 'political_corruption', vdem_political_corruption from wide
),

ranked as (
    select
        gwcode,
        year,
        index_name,
        cume_dist() over (partition by component, year order by pressure) as pressure_rank
    from components
    where pressure is not null
),

indices as (
    select
        gwcode,
        year,
        index_name,
        exp(avg(ln(pressure_rank))) as value,   -- geometric mean of component ranks
        count(*)                    as n_components
    from ranked
    group by gwcode, year, index_name
),

pivoted as (
    select
        gwcode,
        year,
        max(iff(index_name = 'mmp' and n_components >= 2, value, null)) as clio_mmp,
        max(iff(index_name = 'emp' and n_components >= 2, value, null)) as clio_emp,
        max(iff(index_name = 'sfd' and n_components >= 2, value, null)) as clio_sfd,
        max(iff(index_name = 'mmp', n_components, null))                as clio_mmp_n_components,
        max(iff(index_name = 'emp', n_components, null))                as clio_emp_n_components,
        max(iff(index_name = 'sfd', n_components, null))                as clio_sfd_n_components
    from indices
    group by gwcode, year
)

select
    s.gwcode,
    s.year,
    p.clio_mmp,
    p.clio_emp,
    p.clio_sfd,
    p.clio_mmp * p.clio_emp * p.clio_sfd as clio_psi,
    coalesce(p.clio_mmp_n_components, 0) as clio_mmp_n_components,
    coalesce(p.clio_emp_n_components, 0) as clio_emp_n_components,
    coalesce(p.clio_sfd_n_components, 0) as clio_sfd_n_components
from spine s
left join pivoted p
    on p.gwcode = s.gwcode
   and p.year = s.year
