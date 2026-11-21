select u.gwcode, u.year
from {{ ref('stg_ucdp__country_year') }} u
left join {{ ref('dim_country') }} c
    on c.gwcode = u.gwcode
   and u.year between c.first_year and c.last_year
where u.year >= 1990
  and c.gwcode is null