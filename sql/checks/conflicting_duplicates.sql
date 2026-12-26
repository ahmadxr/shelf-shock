-- The same series and month arrives twice with different values.
-- Items moved between CAPMAS tables in 2022, so all price tables are compared together.
-- So are the index changes on the 2010 base and on the 2018/19 base.
select series, month, 'values ' || min(value) || ' and ' || max(value) as detail
from raw.capmas
group by
    case
        when source_table like 'prices\_%' then 'prices'
        when source_table like 'cpi\_%\_change\_%' then split_part(source_table, '_change_', 1)
        else source_table
    end,
    series,
    month
having min(value) <> max(value)
