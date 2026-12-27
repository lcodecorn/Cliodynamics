{{ config(severity='warn') }}

select distinct c.gwcode_a, c.year
from {{ ref('stg_cow__contiguity') }} c
left join {{ ref('int_country_year_spine') }} s
    on s.gwcode = c.gwcode_a
   and s.year = c.year
where c.year >= {{ var('panel_start_year') }}
  and c.contiguity_type = 1
  and s.gwcode is null