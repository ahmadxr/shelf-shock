# Forecast rules for 2027 and 2028

Date: 26 December 2026. This is the second version. The change log at the end says what changed and why.

The model that was tested in [backtest_spec.md](backtest_spec.md) is used on months that have not happened yet. Nothing in the model was changed for this. The results are in [forecast.md](forecast.md).

This is a "what if" answer: **if** the dollar goes where experts expect it, food would rise by this much. It is not a promise.

## What the model gets

| Input | Until the last known month | After it |
|---|---|---|
| Food prices | Real, up to November 2026 | Predicted |
| Street dollar | Real, up to November 2026 | The middle of six expert forecasts |
| Bank dollar | Real, up to August 2026. From September to November it is assumed to move like the street dollar, because the two were almost equal in August and no newer monthly rate was downloaded | The same expert path |
| World food prices | Real, up to November 2026 | World Bank forecast of October 2026 |
| Ramadan and Eid | Real dates | Expected dates for 2027 and 2028 |

The model is fitted on the months up to August 2026, the last one with a real bank rate.

**What is predicted:** food without vegetables, as in the backtest. Total food is given beside it. "2027" means from December 2026 to December 2027.

## The dollar

The forecasts are in `data/reference/expert_forecasts.csv`, each with its source: IMF, S&P, a Reuters poll, Goldman Sachs, Capital Economics and BNP Paribas. All were made between October and December 2026.

1. Every path starts at the bank rate of 24 December 2026.
2. Each forecaster's numbers are joined with a line of steady growth. A forecaster drops out after their last date.
3. The middle, the lowest and the highest forecast are taken in June and December of 2027 and 2028. Those points are joined in the same way.

Several of these forecasts are for the Egyptian fiscal year, which ends in June. News sites often read them as calendar years.

## The range

The range answers: how far off could this be **if the pound does not crash?**

1. **The dollar.** The low end uses the lowest expert path and the high end the highest.
2. **The model.** Pretend that it is December 2017, and predict food prices with the real later dollar given. Do this again for every month after it. Keep only the periods in which the street dollar rose by less than 15%. Leave out the lowest and the highest 10% of the misses, and add the rest to the two ends.

A crash is shown separately, as its own path, because no expert forecast it in 2022 or 2023 and because it does not fit in one range with calm years. The path is BNP Paribas's currency crisis case: the pound loses 25% from July 2027 to June 2028 and 10% in the year after. Both the chart and the table count from December 2026, and the range never gets narrower with time. The report also gives the wide range with past crashes counted: the misses of the "dollar stays" forecast in all periods.

## Other dollars

- **The dollar stays** at its price of November 2026.
- **The dollar rises with past inflation**, 16.7% a year. This was the main path of the first version.
- **The pound crashes**, as described above.

## Were experts right before?

The same model is run on every month since October 2018 with four different dollars: past IMF forecasts (`data/reference/imf_past_dollar.csv`), the inflation rule of the first version, a dollar that stays, and the real later dollar. The IMF is the only forecaster here with a long record. Its dollar is output in pounds divided by output in dollars, for a fiscal year, placed in December. Points less than six months ahead are skipped. For months without a new edition the last one is used. The editions of April 2020 and after April 2025 could not be collected.

A fifth method uses no model at all: prices do not change.

Each forecast is compared with the real price 3, 12 and 24 months later. The miss is given in pounds for food that cost 100 pounds, apart for calm times and for crashes. A crash is a rise of the street dollar by 15% or more in that time. The accuracy chart shows the 12-month forecasts for one month of each year, and the averages over all months. The result is reported whichever way it falls.

## Change log

**Second version, 26 December 2026.** The first version let the dollar rise by 16.7% a year, Egypt's average inflation from 2016 to 2025, and its range counted every past miss. The range for both years together was +9% to +131%.

- **Why the dollar changed.** Average inflation was 14.4% in 2016 to 2020 and 19.1% in 2021 to 2025, after the war in Ukraine, the supply crisis and two devaluations. A 10-year average carries that crisis into 2028, while forecasters expect inflation of about 9% to 11% by then.
- **Why the range changed.** It mixed calm years with crashes, so it described neither.
- **What was known before these rules were written.** The past check had already been run once. It showed that the IMF's dollar would not have made past forecasts better, and that the calm periods could be separated at 15%. The 15% was not tuned. The new forecast and its range had not been run.
- **What was tried and left out.** Giving recent years more weight in the model did not make predictions before June 2023 clearly better, so the model is the same.
