with source as (
    select * from {{ source('wdi', 'raw_wdi_country_year') }}
)

select
    iso3,
    year::int as year,
    max(iff(indicator_code = 'NY.GDP.PCAP.KD',    value, null)) as wdi_gdp_pc_const_usd,
    max(iff(indicator_code = 'NY.GDP.MKTP.KD.ZG', value, null)) as wdi_gdp_growth,
    max(iff(indicator_code = 'FP.CPI.TOTL.ZG',    value, null)) as wdi_inflation,
    max(iff(indicator_code = 'SL.UEM.TOTL.ZS',    value, null)) as wdi_unemployment,
    max(iff(indicator_code = 'SL.UEM.1524.ZS',    value, null)) as wdi_youth_unemployment,
    max(iff(indicator_code = 'SP.POP.TOTL',       value, null)) as wdi_population,
    max(iff(indicator_code = 'SP.URB.TOTL.IN.ZS', value, null)) as wdi_urban_share,
    max(iff(indicator_code = 'SP.URB.GROW',       value, null)) as wdi_urban_growth,
    max(iff(indicator_code = 'SP.DYN.IMRT.IN',    value, null)) as wdi_infant_mortality,
    max(iff(indicator_code = 'SE.TER.ENRR',       value, null)) as wdi_tertiary_enrollment,
    max(iff(indicator_code = 'GC.TAX.TOTL.GD.ZS', value, null)) as wdi_tax_revenue_gdp,
    max(iff(indicator_code = 'MS.MIL.XPND.GD.ZS', value, null)) as wdi_military_exp_gdp
from source
group by iso3, year