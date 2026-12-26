# M0 results: is the data good enough?

26 December 2026. Rerun with `uv run python -m shelfshock.m0`, `shelfshock.gold_check` and `shelfshock.import_shares`.

**Answer:** yes, with limits. Three of the four tests pass. The check against the IMF index fails as written, because its pass mark compared a national index with an urban one.

| Test | Pass mark | Result |
|---|---|---|
| Food index, 7 groups, January 2014 to August 2026 | No missing months, within 1.5 points of published annual rates | **Pass.** 0 of 152 months missing, largest gap 0.65 points |
| Food index against the IMF's | Within 1 point | **Fail as written.** 73% of months are inside, median gap 0.50, largest 3.48 (March 2022) |
| Item prices | 10 of 14 items, at least 2 per group | **Pass.** 14 of 14 |
| Gold-based street dollar against press quotes | At least 15 quotes, median gap under 5% | **Pass.** 53 days, median gap 2.8% |

## Food index

- CAPMAS publishes monthly and annual changes, not one long index. The index is rebuilt from them.
- Monthly changes are used from December 2014. For 2014 only annual changes exist, so that year is worked out backwards from 2015.
- Four errors in CAPMAS's tables affect the index: swapped columns in June 2020, two lost minus signs, and a wrong annual rate in April 2017. Each is listed with its reason in `data/reference/corrections.csv`.
- The two lost minus signs were found with the annual rates, so the annual test is not fully independent for those months.

**Why the IMF test fails.** The IMF's index covers urban Egypt. Its all-items version follows CAPMAS's urban index with a median gap of 0.02 points. The rebuilt index is national. No urban food table was found, so this is proven for all items together, not for food alone.

## Item prices

- Prices are averages for urban Egypt. The index groups are national. Results must say so when they appear together.
- CAPMAS's table has January 2013 and January 2014 swapped, and repeats the month before in January, May and August 2025. Two single prices are clear misprints. All are corrected or set to missing.
- The limit for missing months (8 of 152, no more than 2 in a row) was set after seeing the data.
- Eggs are left out, because two size labels cannot be joined safely.

## Street dollar

The rate comes from gold: the Egyptian price of a gram of 21-karat gold, divided by the world price of the same gold in dollars.

| Period | Days with a press quote | Median gap |
|---|---|---|
| 2013 | 4 | 1.1% |
| 2016 | 9 | 4.1% |
| 2022 to 2024 | 40 | 3.3% |

81% of days are within 10%. The official rate misses the same quotes by a median of 27%.

**Limits**
- **April 2023 is wrong.** Gold was 7% to 34% above the street dollar, 20% on average. The gold price itself is confirmed by a second site, so the method is what fails. A rush into gold is the likely reason.
- Gold also ran about 7% to 9% high in December 2022 and in March, May and June 2023.
- No quote was found for March to November 2022, so the 19% to 22% premium in September and October 2022 is unchecked.
- 32 of the 57 main quotes come from one outlet, Al-Ain.
- The 2013 quotes fall on days when the gold source estimated its prices, so 2013 is not an independent test.

## How much of each item is imported

Share of supply that is imported, 2014 to 2024: imports ÷ (production + imports).

| Item | Product measured | Imported | Lowest and highest year |
|---|---|---|---|
| Tea | Tea | 100% | 100 to 100 |
| Corn oil | Corn oil | 100% | 100 to 100 |
| Lentils | Dry lentils | 99% | 96 to 99 |
| Sunflower oil | Sunflower oil | 95% | 83 to 100 |
| Fava beans | Dry broad beans | 71% | 59 to 78 |
| Frozen beef | All beef | 28% | 20 to 38 |
| Farm chicken | Its feed: soybeans | 98% | 94 to 99 |
| Farm chicken | Its feed: maize | 57% | 53 to 67 |
| Flour and pasta | Wheat | 53% | 42 to 59 |
| Cottonseed oil blend | Cottonseed oil only | 1% | 0 to 5 |
| Sugar | Sugar | 23% | 5 to 35 |
| Rice | Rice | 7% | 1 to 27 |
| Potatoes | Potatoes | 3% | 2 to 7 |
| Tomatoes | Tomatoes | 0% | 0 to 1 |

Source: FAOSTAT food balances, production and trade tables (CC BY 4.0), read on 26 December 2026. Figures are in `data/reference/fao_supply.csv`.

**What this changes**
- **Fava beans move** from "government-influenced" to "imported". Most are imported, and the controls found on them (an export ban and a price-cut deal) also covered lentils and pasta, which are not in that group. Sugar and rice stay, because they had price or ration controls of their own.
- **The cottonseed oil blend is unproven.** Egypt makes about 17,000 tonnes of cottonseed oil a year and imports almost none. CAPMAS prices a blend and does not say what is in it. It stays with "made from imports", and that group's result must also be shown without it.

**Limits**
- FAO marks every food balance figure as imputed. Production of lentils and fava beans is official up to 2023, but fava imports are mostly estimates.
- CAPMAS's own 2024 ratios agree for wheat (44.3% self-sufficient, against 44.7% here) and rice (99.0% against 98.5%). FAO probably starts from Egypt's own statistics, so this is a check for reading errors, not independent proof. Meat does not agree: CAPMAS gives 55.4% for all red meat, FAO 75% for beef.
- The beef row covers all beef. The item priced is an imported product.
- FAO shows no local corn oil production, so its 100% may miss oil pressed in Egypt.
- USDA's reports could not be opened, so they are not used as a second check.

## Diesel

All 14 price changes since 2014 have a source that was opened, in `data/reference/fuel.csv`. The two that were missing:

| Date | Before | After | Sources |
|---|---|---|---|
| 29 June 2017 | 2.35 | 3.65 | [Daily News Egypt](https://www.dailynewsegypt.com/2017/06/29/government-raises-fuel-prices-gasoline-92-surges-egp-5/), [Al Jazeera](https://www.aljazeera.com/economy/2017/6/29/egypt-raises-fuel-prices-for-second-time-in-months) |
| 16 June 2018 | 3.65 | 5.50 | [Daily News Egypt](https://www.dailynewsegypt.com/2018/06/16/government-reduces-fuel-subsides-by-16-66-raises-gasoline-92-to-egp-6-75/), [The Fuel Price](https://www.thefuelprice.com/Feg/en/06-16-2018) |

Prices are Egyptian pounds per litre.
