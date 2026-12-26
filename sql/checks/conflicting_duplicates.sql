-- The same series and month arrives twice with different values.
-- Items moved between CAPMAS tables in 2022, so all price tables are compared together.
select series, month, 'values ' || min(value) || ' and ' || max(value) as detail
from raw.capmas
group by case when source_table like 'prices\_%' then 'prices' else source_table end, series, month
having min(value) <> max(value)
