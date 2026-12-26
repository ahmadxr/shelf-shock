# The what-if tool

Pick how much the dollar goes up, and the tool tells you how much more food would cost in Egypt about six months later.

You can use it in Excel or in Power BI. Both give the same answers:

- [`excel/what_if.xlsx`](../excel/what_if.xlsx): change the yellow cells.
- [`powerbi/shelf_shock.pbip`](../powerbi/shelf_shock.pbip): a dashboard with three pages. Open it in Power BI Desktop (free, Windows) and click "Refresh now" once. The numbers are inside the files, so it needs no database. Keep the whole `powerbi` folder together.

`uv run python -m shelfshock.export` makes both from the newest saved run of the model. It overwrites the Excel file and the report each time, so don't edit them by hand. Change [`export.py`](../src/shelfshock/export.py) or [`powerbi.py`](../src/shelfshock/powerbi.py) instead.

## The rules

- **Formula:** food rise = (1 + dollar rise) ^ effect − 1. The dollar rise is the rise in pounds per dollar: from 50 to 60 pounds is 20%.
- **Effect:** the total effect after six months from the [model](model_spec.md). The street dollar has two versions, gold alone and gold corrected with press quotes. The tool uses the average of the two results.
- **Range:** from the lower of the two low ends to the higher of the two high ends.
- **No number:** when that range includes zero, the data cannot say how much. Excel then shows "Not reliable" and the dashboard shows "?" or leaves the bar out and names the food below the chart. That doesn't mean nothing happens.
- **Which dollar:** "Both dollars" is the normal case. The other two are for times when the bank price and the street price move apart.
- **In the dashboard:** everything is in pounds for food that costs 100 pounds today. The big number is for food without vegetables. The range of each single food appears when you point at its bar. The dollar price under the slider starts from the bank rate of December 2026.
- **Limits of the input:** up to 100%. Below 10% the tool warns that the answer is a guess, because the model learned from big jumps.
- **Month by month (Excel only):** for both dollars together. The model has one number for months 0 to 2 and one for months 3 to 6, so the rise is spread evenly inside each block.

## The answers for a dollar that goes up 20%

| Food | Both dollars | Only the street dollar | Only the official dollar |
|---|---|---|---|
| Food without vegetables | +11% (+6% to +18%) | +8% (+1% to +17%) | not reliable |
| All food | +11% (+6% to +17%) | not reliable | not reliable |
| Bread and cereals | +11% (+6% to +18%) | +9% (+1% to +17%) | not reliable |
| Oils and fats | +9% (+3% to +15%) | +9% (+1% to +16%) | not reliable |
| Dairy and eggs | +11% (+6% to +17%) | not reliable | not reliable |
| Meat | +13% (+2% to +25%) | not reliable | not reliable |
| Sugar and sweets | +9% (+3% to +17%) | +10% (+3% to +17%) | not reliable |
| Vegetables | +11% (+3% to +20%) | not reliable | not reliable |

Most of the rise comes early. With both dollars up 20%, food without vegetables is up about 3% in the same month, 9% after two months and 11% after six.

## What to keep in mind

- This is only the part that moves with the dollar. Other price rises come on top.
- The ranges are wide, because Egypt had only a few devaluations since 2014.
- The model leans towards the street dollar, but the official one may matter just as much. The lead comes mostly from the jump before February 2024.
- It says nothing about a dollar that goes down.
- When the model was given the real dollar price of past years, it was about 4 points off after a year in calm times and 18 when the pound crashed ([accuracy](forecast.md#how-accurate-is-it)).

## How it was checked

- I compared the answers from Excel and Power BI themselves with Python. Excel matched in 96 of 96 cases (4 rises, 3 dollars, 8 foods) and Power BI in 480 of 480 (20 rises).
- The report files follow Microsoft's published [file format](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report) and pass its [schemas](https://github.com/microsoft/json-schemas).
- The look of the dashboard follows the [dashboard-design guide](https://github.com/abdiraimov-otabek/dashboard-design-skill) (MIT licence).
