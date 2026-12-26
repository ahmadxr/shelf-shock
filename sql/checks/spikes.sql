-- A price that moves over 20% in one month and moves back over 20% the next.
-- Tomatoes and potatoes are left out: their prices really do this.
-- Prices of zero are the zero_prices check's job, so they count as missing here.
with prices as (
    select item, month, case when price > 0 then price end as price
    from marts.fct_price_monthly
    where item not in ('tomatoes', 'potatoes')
),
changes as (
    select
        item,
        month,
        price,
        ln(price / lag(price) over w) as change,
        ln(lead(price) over w / price) as next_change
    from prices
    window w as (partition by item order by month)
)
select
    item as series,
    month,
    'price ' || round(price::numeric, 2) || ', change ' || round((100 * (exp(change) - 1))::numeric)
        || '%, then ' || round((100 * (exp(next_change) - 1))::numeric) || '%' as detail
from changes
where abs(change) > ln(1.2) and abs(next_change) > ln(1.2) and sign(change) <> sign(next_change)
