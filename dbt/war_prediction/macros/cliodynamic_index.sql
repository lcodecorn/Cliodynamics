{#
    Turn a long table of oriented components (gwcode, year, index_name, component, pressure)
    into one row per spine country-year with MMP, EMP, SFD and PSI:
      1. percentile rank of each component among countries in the same year (cume_dist, 0 to 1);
      2. sub-index = geometric mean of the component ranks, if at least 2 components are present;
      3. PSI = MMP x EMP x SFD.
    `components` is the name of a CTE or relation; `prefix` names the output columns.
#}
{% macro cliodynamic_index(components, prefix) %}

ranked as (
    select
        gwcode,
        year,
        index_name,
        cume_dist() over (partition by component, year order by pressure) as pressure_rank
    from {{ components }}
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
        max(iff(index_name = 'mmp' and n_components >= 2, value, null)) as mmp,
        max(iff(index_name = 'emp' and n_components >= 2, value, null)) as emp,
        max(iff(index_name = 'sfd' and n_components >= 2, value, null)) as sfd
    from indices
    group by gwcode, year
)

select
    s.gwcode,
    s.year,
    p.mmp                   as {{ prefix }}_mmp,
    p.emp                   as {{ prefix }}_emp,
    p.sfd                   as {{ prefix }}_sfd,
    p.mmp * p.emp * p.sfd   as {{ prefix }}_psi
from {{ ref('int_country_year_spine') }} s
left join pivoted p
    on p.gwcode = s.gwcode
   and p.year = s.year

{% endmacro %}
