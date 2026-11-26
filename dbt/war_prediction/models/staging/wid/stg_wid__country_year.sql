with source as (
    select * from {{ source('wid', 'raw_wid_inequality') }}
)

select
    iso3,
    year::int as year,
    max(iff(variable = 'sptinc992j' and percentile = 'p90p100', value, null)) as wid_top10_income_share,
    max(iff(variable = 'sptinc992j' and percentile = 'p99p100', value, null)) as wid_top1_income_share,
    max(iff(variable = 'sptinc992j' and percentile = 'p0p50',   value, null)) as wid_bottom50_income_share,
    max(iff(variable = 'shweal992j' and percentile = 'p90p100', value, null)) as wid_top10_wealth_share
from source
group by iso3, year