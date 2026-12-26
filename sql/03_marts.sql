-- Marts: the tables that charts, the model and Power BI read.
-- A month without a value stays in the table as null. Nothing is filled in.

create table marts.dim_month as
select
    m::date as month,
    extract(year from m)::int as year,
    extract(month from m)::int as month_of_year,
    m between date '2014-01-01' and date '2026-08-01' as in_study
from generate_series(
    timestamp '2010-01-01',  -- not date: see the note on time zones in 02_staging.sql
    (select max(month) from raw.capmas),
    interval '1 month'
) m;
alter table marts.dim_month add primary key (month);

create table marts.dim_item as
select
    item,
    label,
    exposure,
    cpi_group,
    (select string_agg(commodity, ' + ' order by commodity)
     from staging.item_world_price w where w.item = i.item) as world_price
from reference.item_map i;
alter table marts.dim_item add primary key (item);

create table marts.dim_food_group as
select food_group, label from reference.cpi_groups;
alter table marts.dim_food_group add primary key (food_group);

-- Urban average prices, pounds.
create table marts.fct_price_monthly as
select item, month, price, status from staging.item_price;
alter table marts.fct_price_monthly
    add primary key (item, month),
    add foreign key (item) references marts.dim_item,
    add foreign key (month) references marts.dim_month;

-- National food index, on CAPMAS's 2018/19 base.
create table marts.fct_cpi_monthly as
with grid as (
    select g.food_group, m.month
    from marts.dim_food_group g
    cross join marts.dim_month m
    where m.month >= date '2014-01-01'
),
steps as (
    select
        food_group,
        g.month,
        case when g.month = date '2014-12-01' then 0 else ln(1 + r.monthly / 100) end as step
    from grid g
    left join staging.cpi_rate r using (food_group, month)
    where g.month >= date '2014-12-01'
),
-- From December 2014: multiply up the monthly changes. sum() skips nulls, which
-- would hide a missing month, so the index stops where the first one is.
forward as (
    select
        food_group,
        month,
        case when count(step) over up_to_now = count(*) over up_to_now
            then exp(sum(step) over up_to_now)
        end as level
    from steps
    window up_to_now as (partition by food_group order by month)
),
-- Before that only annual changes exist: divide the same month of 2015 by its change.
backward as (
    select
        f.food_group,
        (f.month - interval '1 year')::date as month,
        f.level / (1 + r.annual / 100) as level
    from forward f
    join staging.cpi_rate r using (food_group, month)
    where f.month between date '2015-01-01' and date '2015-11-01'
),
chained as (
    select food_group, month, level, 'monthly_rate' as rule from forward
    union all
    select food_group, month, level, 'annual_rate' from backward
),
base as (  -- the first level CAPMAS publishes sets the scale
    select c.food_group, p.level / c.level as scale
    from chained c
    join staging.cpi_level_published p using (food_group, month)
    where c.month = date '2020-01-01'
)
select
    c.food_group,
    c.month,
    c.level * b.scale as level,
    c.rule,
    r.correction
from chained c
left join base b using (food_group)
left join staging.cpi_rate r using (food_group, month);
alter table marts.fct_cpi_monthly
    add primary key (food_group, month),
    add foreign key (food_group) references marts.dim_food_group,
    add foreign key (month) references marts.dim_month;

-- Pounds per dollar. Official: IMF first, World Bank where the IMF has no value.
-- Street: what gold costs in Egypt against what it costs in the world.
create table marts.fct_fx_monthly as
with gold as (
    select
        date_trunc('month', day::timestamp)::date as month,
        avg(egp_per_gram_21k) as egp_per_gram_21k,
        count(*)::int as gold_days
    from raw.gold_egypt
    group by 1
),
rates as (
    select
        m.month,
        coalesce(imf.egp_per_usd, wb.egp_per_usd) as official,
        case
            when imf.egp_per_usd is not null then 'IMF'
            when wb.egp_per_usd is not null then 'World Bank'
        end as official_source,
        -- 31.1035 grams in a troy ounce; 21-karat gold is 87.5% pure
        g.egp_per_gram_21k / (w.price / 31.1035 * 0.875) as street,
        g.gold_days
    from marts.dim_month m
    left join raw.official_rate imf on imf.month = m.month and imf.source = 'IMF'
    left join raw.official_rate wb on wb.month = m.month and wb.source = 'World Bank'
    left join gold g on g.month = m.month
    left join staging.world_price w on w.month = m.month and w.commodity = 'Gold'
)
select *, 100 * (street / official - 1) as street_premium_pct from rates;
alter table marts.fct_fx_monthly
    add primary key (month),
    add foreign key (month) references marts.dim_month;

-- Dollars, in the World Bank's units. 'Food' is its food price index.
create table marts.fct_world_price_monthly as
select n.commodity, m.month, w.price
from (select commodity from staging.item_world_price union select 'Gold' union select 'Food') n
cross join marts.dim_month m
left join staging.world_price w using (commodity, month);
alter table marts.fct_world_price_monthly
    add primary key (commodity, month),
    add foreign key (month) references marts.dim_month;
