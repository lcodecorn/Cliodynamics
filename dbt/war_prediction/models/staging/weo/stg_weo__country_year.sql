with source as (
    select * from {{ source('weo', 'raw_weo_fiscal') }}
),

cleaned as (
    select
        case iso_weo when 'UVK' then 'XKX' else iso_weo end    as iso3,   -- WEO codes Kosovo as UVK
        year::int                                             as year,
        subject_code,
        try_to_double(replace(value, ',', ''))                as value,  -- "1,234.5" -> 1234.5, "n/a" -> null
        try_to_number(estimates_start_after)                  as estimates_start_after
    from source
)

select
    iso3,
    year,
    max(iff(subject_code = 'GGXWDG_NGDP', value, null)) as weo_gov_debt_gdp,
    max(iff(subject_code = 'GGXCNL_NGDP', value, null)) as weo_fiscal_balance_gdp,
    max(iff(subject_code = 'GGR_NGDP',    value, null)) as weo_gov_revenue_gdp,
    max(iff(subject_code = 'GGX_NGDP',    value, null)) as weo_gov_expenditure_gdp,
    -- true if any of the four values is an IMF estimate or projection
    -- (year after "Estimates Start After", or that date is unknown)
    boolor_agg(estimates_start_after is null or year > estimates_start_after) as weo_is_estimate
from cleaned
where value is not null
group by iso3, year