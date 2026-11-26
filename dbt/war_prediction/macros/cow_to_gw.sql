{% macro cow_to_gw(code, year) -%}
case
    when {{ code }} = 255 then 260                          -- Germany (COW 255, GW 260)
    when {{ code }} = 679 then 678                          -- Yemen (COW 679, GW 678)
    when {{ code }} = 345 and {{ year }} >= 2006 then 340   -- Serbia after Montenegro's independence
    else {{ code }}
end
{%- endmacro %}