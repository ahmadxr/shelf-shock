-- CAPMAS's published index level and its monthly change disagree by over 0.5 points.
with levels as (
    select
        food_group,
        month,
        100 * (level / lag(level) over (partition by food_group order by month) - 1) as from_levels
    from staging.cpi_level_published
)
select
    food_group as series,
    month,
    'levels give ' || round(from_levels::numeric, 2) || ', monthly change is '
        || round(monthly::numeric, 2) as detail
from levels
join staging.cpi_rate using (food_group, month)
where abs(from_levels - monthly) > 0.5
