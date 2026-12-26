-- A month of the study period with no value. Prices that a listed correction
-- removed are not reported again: corrections.csv already explains them.
with needed as (
    select 'price' as fact, i.item as series, m.month
    from marts.dim_item i cross join marts.dim_month m where m.in_study
    union all
    select 'index', g.food_group, m.month
    from marts.dim_food_group g cross join marts.dim_month m where m.in_study
    union all
    select 'rate', r.series, m.month
    from (values ('official'), ('street')) r (series) cross join marts.dim_month m where m.in_study
    union all
    select 'world', c.commodity, m.month
    from (select distinct commodity from marts.fct_world_price_monthly) c
    cross join marts.dim_month m where m.in_study
),
present as (
    select 'price' as fact, item as series, month from marts.fct_price_monthly
    where price is not null or status = 'removed'
    union all
    select 'index', food_group, month from marts.fct_cpi_monthly where level is not null
    union all
    select 'rate', 'official', month from marts.fct_fx_monthly where official is not null
    union all
    select 'rate', 'street', month from marts.fct_fx_monthly where street is not null
    union all
    select 'world', commodity, month from marts.fct_world_price_monthly where price is not null
)
select series, month, 'no ' || fact as detail
from needed
where not exists (
    select 1 from present p
    where p.fact = needed.fact and p.series = needed.series and p.month = needed.month
)
