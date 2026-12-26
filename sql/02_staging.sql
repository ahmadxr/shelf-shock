-- Staging layer: clean months and names, and the listed corrections applied.
-- Every correction reads the published values, so their order does not matter.

-- 1. Item prices --------------------------------------------------------------

create table staging.item_published as
select
    i.item,
    c.month,
    min(nullif(c.value, 0)) as price  -- zero means no price
from raw.capmas c
join reference.item_map i on i.capmas_series = c.series
where c.source_table like 'prices\_%'
group by i.item, c.month;

create table staging.item_price as
with span as (
    select min(month) as first_month, max(month) as last_month from staging.item_published
),
-- ::timestamp keeps time zones out. Without it, Egypt's midnight clock change
-- moves the series by an hour and the last month is lost.
grid as (
    select i.item, m::date as month
    from reference.item_map i
    cross join span
    cross join generate_series(first_month::timestamp, last_month, interval '1 month') m
),
fix as (
    select series, to_date(month, 'YYYY-MM') as month, action, value
    from reference.corrections
    where dataset = 'items'
    union all
    -- A swap changes both months.
    select series, to_date(value, 'YYYY-MM'), action, month
    from reference.corrections
    where dataset = 'items' and action = 'swap_with'
),
joined as (
    select
        g.item,
        g.month,
        now.price as published,
        before.price as month_before,
        other.price as swapped,
        fao.price as fao,
        f.action
    from grid g
    left join staging.item_published now using (item, month)
    left join staging.item_published before
        on before.item = g.item and before.month = g.month - interval '1 month'
    left join fix f on f.month = g.month and f.series in (g.item, '*')
    left join staging.item_published other
        on f.action = 'swap_with'
        and other.item = g.item
        and other.month = to_date(f.value, 'YYYY-MM')
    left join reference.item_map i on i.item = g.item
    left join raw.fao_price fao on fao.series = i.fao_series and fao.month = g.month
)
select
    item,
    month,
    case
        when action = 'swap_with' then swapped
        when action = 'set_missing' then null
        when action = 'repeated_month' and published = month_before then fao
        else published
    end as price,
    case
        when action = 'swap_with' then 'swapped'
        when action = 'set_missing' then 'removed'
        when action = 'repeated_month' and published = month_before
            then case when fao is null then 'removed' else 'from_fao' end
        when published is null then 'not_published'
        else 'published'
    end as status
from joined;

alter table staging.item_price add primary key (item, month);

-- 2. Food index: monthly and annual changes, in percent -----------------------

create table staging.cpi_rate as
with published as (
    select
        g.food_group,
        c.month,
        min(c.value) filter (where c.source_table like 'cpi\_monthly\_%') as monthly,
        min(c.value) filter (where c.source_table like 'cpi\_annual\_%') as annual
    from raw.capmas c
    join reference.cpi_groups g on g.capmas_series = c.series
    where c.source_table like 'cpi\_%\_change\_%'
    group by g.food_group, c.month
),
fix as (
    select series, to_date(month, 'YYYY-MM') as month, action, value
    from reference.corrections
    where dataset = 'cpi'
)
select
    p.food_group,
    p.month,
    case f.action
        when 'swap_monthly_annual' then p.annual
        when 'set_monthly' then f.value::double precision
        else p.monthly
    end as monthly,
    case f.action
        when 'swap_monthly_annual' then p.monthly
        when 'ignore_annual' then null
        else p.annual
    end as annual,
    f.action as correction
from published p
left join fix f on f.month = p.month and f.series in (p.food_group, '*');

alter table staging.cpi_rate add primary key (food_group, month);

create table staging.cpi_level_published as
select g.food_group, c.month, min(c.value) as level
from raw.capmas c
join reference.cpi_groups g on g.capmas_series = c.series
where c.source_table like 'cpi\_level\_%'
group by g.food_group, c.month;

alter table staging.cpi_level_published add primary key (food_group, month);

-- 3. World prices: the World Bank marks some names with ** or a stray space ----

create table staging.world_price as
select rtrim(commodity, ' *') as commodity, month, price
from raw.world_price;

alter table staging.world_price add primary key (commodity, month);

-- "Maize + Soybean meal" means the item has two world prices.
create table staging.item_world_price as
select i.item, rtrim(part, ' *') as commodity
from reference.item_map i
cross join regexp_split_to_table(i.world_price, ' \+ ') part;
