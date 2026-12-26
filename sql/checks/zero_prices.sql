-- A price, index level or exchange rate that is zero or below.
select item as series, month, 'price ' || price as detail
from marts.fct_price_monthly where price <= 0
union all
select food_group, month, 'level ' || level from marts.fct_cpi_monthly where level <= 0
union all
select 'official', month, 'rate ' || official from marts.fct_fx_monthly where official <= 0
union all
select 'street', month, 'rate ' || street from marts.fct_fx_monthly where street <= 0
union all
select commodity, month, 'price ' || price from marts.fct_world_price_monthly where price <= 0
