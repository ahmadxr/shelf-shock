# About the charts

Redraw them with `uv run python -m shelfshock.charts`. Every number is calculated from the database.

| Chart | Question it answers |
|---|---|
| [1_which_dollar](1_which_dollar.png) | What did food do when the two dollars moved differently? |
| [2_five_devaluations](2_five_devaluations.png) | How did food move after each devaluation? |
| [3_food_groups](3_food_groups.png) | How much did each food go up from 2022 to 2025, and when? |
| [4_imported_and_local](4_imported_and_local.png) | Did imported food move differently from local food? |
| [5_verdict](5_verdict.png) | What do we learn from all of it? |
| [detail/food_group_paths](detail/food_group_paths.png) | How did each food group move, month by month, after each devaluation? |

## Words used

- **Official dollar:** the bank rate, as a monthly average.
- **Street dollar:** the price of a dollar outside the banks. No public series exists, so it is worked out from gold: the Egyptian price of a gram of gold divided by the world price of the same gold in dollars.
- **Food prices:** the national consumer price index for food and non-alcoholic drinks, from CAPMAS.
- **Change after a devaluation:** from the month before it to the last month shown.
- **Steady years (verdict, finding 2):** 12-month periods when the official dollar moved less than 3% and the street dollar less than 8%. Food rose between 0% and 20% in them, with a middle value of 10%.

## Limits

- **The charts show what moved together, not what caused it.** World prices, harvests, Ramadan and fuel also move food prices. Food also rose in most years without a devaluation.
- **Food may react late.** Part of the rise from March 2023 to February 2024 may come from the official devaluations of October 2022 and January 2023.
- **That rise was uneven.** Food rose 22% in the ten months to January 2024, then 16% in February 2024 alone.
- **The street dollar is an estimate.** It ran too high from March to June 2023, by about 20% in April. Between the press reports of March 2023 and February 2024 the street dollar rose 82%, not 67%, but March 2023 has only one report.
- **Two periods are weaker.** Gold prices before March 2016 are partly the source's own estimates. No press quote was found to check March to November 2022.
- **The verdict is not a winner.** The official dollar alone missed the rise of 2023, but the street dollar alone would have overstated the rise of 2016. The size and speed of the effect are not measured yet.
- **The local comparison is weak.** Only potatoes and tomatoes are local, and their prices swing widely (34% and 95%).
- **The end date matters for vegetables.** They cost 191 in February 2025 and 248 in August 2026, against 100 in February 2022. The other groups differ by at most 17 between the two dates.
- **Windows differ in length.** The March 2016 window ends after 7 months and the March 2022 window after 6, because another devaluation followed.
- **Item prices in chart 4 are averages for urban Egypt**, while the food index is national. In February 2024 item prices jumped more than the index (corn oil 36%, the oils group 14%), so part of the falls after it may be that jump being undone.
- **The contents of the cottonseed oil blend are not published**, so its place under "made from imports" is an assumption.
- **The dollar in chart 3 is the official one.** In February 2022 and February 2025 the street dollar was within 2% of it.
- No price was published for frozen beef in February 2025.

## Sources

CAPMAS (food prices), IMF and World Bank (official rate), Gramaty, CC BY 4.0 (Egyptian gold price), World Bank (world gold price). Press quotes are listed with links in `data/reference/press_quotes.csv`.
