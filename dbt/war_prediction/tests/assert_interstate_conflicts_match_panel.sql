-- fct_interstate_conflict_country_year must have a row exactly for the panel country-years
-- flagged with interstate_conflict_t = 1. Returns the country-years where the two disagree.
select
    coalesce(p.iso3, i.iso3) as iso3,
    coalesce(p.year, i.year) as year,
    p.interstate_conflict_t,
    i.interstate_conflicts
from {{ ref('fct_country_year_panel') }} p
full outer join {{ ref('fct_interstate_conflict_country_year') }} i
    on i.iso3 = p.iso3
   and i.year = p.year
where (p.interstate_conflict_t = 1 and i.iso3 is null)
   or (i.iso3 is not null and coalesce(p.interstate_conflict_t, 0) = 0)
