with source as (
    select * from {{ source('ucdp', 'raw_ucdp_acd') }}
)

select
    conflict_id::int              as conflict_id,
    year::int                     as year,
    location,
    side_a,
    side_b,
    incompatibility::int          as incompatibility,
    territory_name,
    intensity_level::int          as intensity_level,      -- 1 = 25-999 deaths, 2 = 1000+
    cumulative_intensity::int     as cumulative_intensity,
    type_of_conflict::int         as type_of_conflict,     -- 1 extrasystemic, 2 interstate, 3 intrastate, 4 internationalized intrastate
    try_to_date(start_date)       as start_date,
    try_to_date(start_date2)      as start_date2,
    ep_end::int                   as episode_ended,
    try_to_date(ep_end_date)      as episode_end_date,
    gwno_a,                                                -- kept as text: can list several countries
    gwno_b,
    gwno_loc,
    region,
    _source_version
from source