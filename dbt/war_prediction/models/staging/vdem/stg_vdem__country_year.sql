with source as (
    select * from {{ source('vdem', 'raw_vdem_country_year') }}
)

select
    case
        -- V-Dem codes Czechoslovakia as CZE; the panel uses CSK until 1992
        when country_text_id = 'CZE' and year::int <= 1992 then 'CSK'
        -- add other exceptions here after the check in step 5
        else country_text_id
    end                                 as iso3,
    year::int                           as year,
    country_text_id                     as vdem_country_code,
    country_name                        as vdem_country_name,
    try_to_double(v2x_polyarchy)        as vdem_electoral_democracy,
    try_to_double(v2x_libdem)           as vdem_liberal_democracy,
    try_to_number(v2x_regime)           as vdem_regime_type,
    try_to_double(v2x_civlib)           as vdem_civil_liberties,
    try_to_double(v2x_clphy)            as vdem_physical_integrity,
    try_to_double(v2csreprss)           as vdem_cso_repression,
    try_to_double(v2x_corr)             as vdem_political_corruption,
    try_to_double(v2x_rule)             as vdem_rule_of_law,
    _source_version
from source