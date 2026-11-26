select
    gwid::int                   as gwcode,
    statename                   as epr_state_name,
    from_year::int              as from_year,
    to_year::int                as to_year,
    group_name,
    gwgroupid                   as group_id,
    try_to_double(size)         as group_size,     -- share of country population, 0 to 1
    upper(trim(status))         as status
from {{ source('epr', 'raw_epr_core') }}