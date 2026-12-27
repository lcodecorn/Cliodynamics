{{ config(severity='warn') }}

-- UCDP conflict-years located in a territory that was not an independent state in the Gleditsch-Ward list that
-- year, from the first panel year to 1989. Expected: wars of independence and anti-colonial wars fought before
-- independence (Algeria 1954-61, Kenya 1952-56, Indochina 1946-53, Angola and Mozambique to 1974...), Hyderabad
-- 1947-48, Grenada 1983 (a microstate), and South Vietnam in 1975 (it ended before 31 December). They are outside
-- the panel's country universe; from 1990, assert_ucdp_locations_in_dim_country requires every location to match.
select u.gwcode, u.year
from {{ ref('stg_ucdp__country_year') }} u
left join {{ ref('dim_country') }} c
    on c.gwcode = u.gwcode
   and u.year between c.first_year and c.last_year
where u.year >= {{ var('panel_start_year') }}
  and u.year < 1990
  and c.gwcode is null
