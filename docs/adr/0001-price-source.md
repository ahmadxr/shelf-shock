# 0001. Take food prices from CAPMAS directly

Date: 26 December 2026. Status: accepted.

## Decision

Food prices come from CAPMAS, Egypt's statistics agency, through its own data service. The food index leads the results. Prices of 14 single items come second.

## Why

Every monthly source we found for item prices in Egypt copies CAPMAS. Using the original removes one place where errors can enter.

| Option | Why it was turned down |
|---|---|
| WFP food prices | It equals CAPMAS only from October 2015. Before that, single months differ by up to 77% for flour, 55% for tomatoes and 18% for sugar. The source changed without a note. No single WFP series covers both the 2016 and the 2024 devaluation. |
| IMF food index | It covers urban Egypt, has no food groups and ends in October 2025. It is kept as a check. |
| FAO price tool | It starts in 2015 and covers 6 of our 14 items. Its prices also come from CAPMAS. It is kept to fill gaps. |

The index leads because it has no missing months, and because single items overshoot. In February 2024 the oils group rose 14%, while corn oil rose 36%. The meat group rose 25%, while farm chicken rose 37%.

## What we accept

- **One origin.** No independent price source was found. If CAPMAS is wrong, WFP and FAO will usually be wrong in the same way.
- **CAPMAS makes errors.** They include swapped months, repeated months and lost minus signs. Each fix is listed with its reason in `data/reference/corrections.csv`, and the raw files are never changed.
- **The service is undocumented** and may change. Every raw response is saved, with its web address, date and fingerprint, in `data/manifest.csv`.
- **Two different populations.** The food index is national and the item prices are urban. Results must say so when they appear together.
- **The raw tables are not published.** CAPMAS does not say whether they may be. The repo holds code, charts and results.

## What would change this

- CAPMAS stops the service or revises its history.
- A monthly price series that CAPMAS did not collect becomes available.
