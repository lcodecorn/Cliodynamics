with spine as (
    select * from {{ ref('int_country_year_spine') }}
),

countries as (
    select * from {{ ref('dim_country') }}
),

ucdp as (
    select * from {{ ref('stg_ucdp__country_year') }}
),

vdem as (
    select * from {{ ref('stg_vdem__country_year') }}
),

wdi as (
    select * from {{ ref('stg_wdi__country_year') }}
),

wpp as (
    select * from {{ ref('stg_wpp__country_year') }}
),

epr as (
    select * from {{ ref('int_epr_country_year') }}
),

wid as (
    select * from {{ ref('stg_wid__country_year') }}
),

weo as (
    select * from {{ ref('stg_weo__country_year') }}
),

history as (
    select * from {{ ref('int_conflict_history') }}
),

neighbors as (
    select * from {{ ref('int_neighbor_conflict') }}
),

clio as (
    select * from {{ ref('int_cliodynamic_indices') }}
),

clio_dyn as (
    select * from {{ ref('int_cliodynamic_indices_dynamic') }}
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
        coalesce(u.interstate_conflict, 0)  as interstate_conflict_t,
        h.years_since_conflict,
        h.no_conflict_since_1946,
        h.n_conflict_years_since_1946,
        nb.n_land_neighbors,
        nb.n_neighbors_in_conflict,
        nb.n_neighbors_in_conflict > 0                                    as any_neighbor_in_conflict,
        nb.n_neighbors_in_conflict / nullif(nb.n_land_neighbors, 0)       as share_neighbors_in_conflict,
        v.vdem_electoral_democracy,
        v.vdem_liberal_democracy,
        v.vdem_regime_type,
        v.vdem_civil_liberties,
        v.vdem_physical_integrity,
        v.vdem_cso_repression,
        v.vdem_political_corruption,
        v.vdem_rule_of_law,
        w.wdi_gdp_pc_const_usd,
        w.wdi_gdp_growth,
        w.wdi_inflation,
        w.wdi_unemployment,
        w.wdi_youth_unemployment,
        w.wdi_population,
        w.wdi_urban_share,
        w.wdi_urban_growth,
        w.wdi_infant_mortality,
        w.wdi_tertiary_enrollment,
        w.wdi_tax_revenue_gdp,
        w.wdi_military_exp_gdp,
        p.wpp_youth_bulge_15_24,
        p.wpp_youth_bulge_15_29,
        p.wpp_median_age,
        p.wpp_pop_growth,
        p.wpp_fertility_rate,
        p.wpp_life_expectancy,
        p.wpp_net_migration_thousands,
        p.wpp_is_projection,
        e.epr_n_relevant_groups,
        e.epr_n_excluded_groups,
        e.epr_excluded_pop_share,
        e.epr_discriminated_pop_share,
        e.epr_largest_excluded_group,
        e.epr_monopoly_or_dominant,
        e.epr_state_collapse,
        e.epr_is_carried_forward,
        wi.wid_top10_income_share,
        wi.wid_top1_income_share,
        wi.wid_bottom50_income_share,
        wi.wid_top10_wealth_share,
        wo.weo_gov_debt_gdp,
        wo.weo_fiscal_balance_gdp,
        wo.weo_gov_revenue_gdp,
        wo.weo_gov_expenditure_gdp,
        wo.weo_is_estimate,
        cl.clio_mmp,
        cl.clio_emp,
        cl.clio_sfd,
        cl.clio_psi,
        cd.clio_dyn_mmp,
        cd.clio_dyn_emp,
        cd.clio_dyn_sfd,
        cd.clio_dyn_psi
    from spine s
    join countries c
        on c.gwcode = s.gwcode
    left join ucdp u
        on u.gwcode = s.gwcode
       and u.year = s.year
    left join vdem v
        on v.iso3 = s.iso3
       and v.year = s.year
    left join wdi w
        on w.iso3 = s.iso3
       and w.year = s.year
    left join wpp p
        on p.iso3 = s.iso3
       and p.year = s.year
    left join epr e
        on e.gwcode = s.gwcode
       and e.year = s.year
    left join wid wi
        on wi.iso3 = s.iso3
       and wi.year = s.year
    left join history h
        on h.iso3 = s.iso3
       and h.year = s.year
    left join neighbors nb
        on nb.gwcode = s.gwcode
       and nb.year = s.year
    left join weo wo
        on wo.iso3 = s.iso3
       and wo.year = s.year
    left join clio cl
        on cl.gwcode = s.gwcode
       and cl.year = s.year
    left join clio_dyn cd
        on cd.gwcode = s.gwcode
       and cd.year = s.year
),

-- The next five years of each country, for the five-year target
future as (
    select
        *,
        max(conflict_t) over (partition by iso3 order by year rows between 1 following and 5 following)
            as conflict_next_5y,
        count(*) over (partition by iso3 order by year rows between 1 following and 5 following)
            as n_years_next_5y,
        max(year) over (partition by iso3 order by year rows between 1 following and 5 following)
            as last_year_next_5y,
        min(iff(conflict_t = 1, year, null)) over (partition by iso3 order by year rows between 1 following and 5 following)
            as first_conflict_year_next_5y
    from joined
)

select
    * exclude (conflict_next_5y, n_years_next_5y, last_year_next_5y, first_conflict_year_next_5y),
    lead(conflict_t) over (partition by iso3 order by year) as conflict_incidence_t1,
    case
        when conflict_t = 1 then null   -- already in conflict: not at risk of onset
        else lead(conflict_t) over (partition by iso3 order by year)
    end as conflict_onset_t1,
    -- Onset within five years: a civil conflict in any year from t+1 to t+5, for a country at peace in t.
    -- Null when the five-year window is not complete (last five panel years, or a state that ends within it),
    -- so that recent years are not counted as "no onset" before their outcome is known.
    case
        when conflict_t = 1 then null
        when n_years_next_5y < 5 or last_year_next_5y <> year + 5 then null
        else conflict_next_5y
    end as conflict_onset_5y,
    case
        when conflict_t = 0 and n_years_next_5y = 5 and last_year_next_5y = year + 5
            then first_conflict_year_next_5y - year
    end as years_to_onset_5y
from future