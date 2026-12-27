with source as (
    select
        state1no::int  as cow_a,
        state2no::int  as cow_b,
        year::int      as year,
        conttype::int  as contiguity_type
    from {{ source('cow', 'raw_cow_contiguity') }}
    where year::int >= {{ var('panel_start_year') - 1 }}
),

mapped as (
    select
        {{ cow_to_gw('cow_a', 'year') }} as gwcode_a,
        {{ cow_to_gw('cow_b', 'year') }} as gwcode_b,
        year,
        contiguity_type
    from source
)

-- One row per pair and year. Two COW codes can map to the same GW code in a
-- transition year (Germany 1990: West Germany 260 and unified Germany 255),
-- and a few pairs are listed twice in a year. Keep the closest contact
-- (lowest contiguity_type: 1 = land border).
select
    gwcode_a,
    gwcode_b,
    year,
    min(contiguity_type) as contiguity_type
from mapped
group by gwcode_a, gwcode_b, year