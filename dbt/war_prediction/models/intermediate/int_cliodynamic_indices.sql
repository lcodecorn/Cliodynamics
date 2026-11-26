{#
    Cliodynamic indices, LEVEL version: how much pressure a country is under compared with
    other countries in the same year. Inspired by Turchin's Political Stress Index
    (PSI = MMP x EMP x SFD). Components: int_cliodynamic_components. Method: macro cliodynamic_index.
#}

with components as (
    select * from {{ ref('int_cliodynamic_components') }}
),

{{ cliodynamic_index('components', 'clio') }}
