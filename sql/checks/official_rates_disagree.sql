-- The IMF and the World Bank disagree on the official rate by over 2%.
select
    'official' as series,
    month,
    'IMF ' || round(imf.egp_per_usd::numeric, 2) || ', World Bank '
        || round(wb.egp_per_usd::numeric, 2) as detail
from raw.official_rate imf
join raw.official_rate wb using (month)
where imf.source = 'IMF' and wb.source = 'World Bank'
    and abs(wb.egp_per_usd / imf.egp_per_usd - 1) > 0.02
