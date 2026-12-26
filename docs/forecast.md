# Forecast: food prices in 2027 and 2028

Written by `src/shelfshock/forecast.py`. Do not edit by hand. The rules are in [forecast_spec.md](forecast_spec.md).

![Forecast of food prices in Egypt for 2027 and 2028](charts/6_forecast.png)

**If the dollar goes where experts expect it**, from 54 pounds now to about 55 at the end of 2027 and 56 at the end of 2028, food would cost about 7% more in December 2027 than in December 2026, and rise about 7% in the year after.

| Food without vegetables | Forecast | Range without a crash | Range with past crashes counted |
|---|---|---|---|
| 2027 | +7% | −3% to +17% | −1% to +53% |
| 2028 | +7% | 0% to +17% | +1% to +65% |
| both years | +15% | +2% to +26% | +2% to +116% |

| Total food | Forecast | Range without a crash | Range with past crashes counted |
|---|---|---|---|
| 2027 | +7% | −6% to +19% | −1% to +47% |
| 2028 | +9% | 0% to +17% | +1% to +62% |
| both years | +17% | −1% to +29% | +1% to +116% |

"2027" means from December 2026 to December 2027. The range without a crash runs from the lowest to the highest expert forecast of the dollar, plus the usual miss of the model.

## What experts expect

Pounds for one dollar. Each number and its source are in [expert_forecasts.csv](../data/reference/expert_forecasts.csv).

| Forecast | June 2027 | December 2027 | June 2028 | December 2028 |
|---|---|---|---|---|
| Goldman Sachs | 52 | 50 |  |  |
| S&P | 52 | 53 | 55 | 56 |
| Reuters poll | 52 | 53 | 55 | 54 |
| BNP Paribas | 56 | 58 | 59 | 60 |
| IMF | 55 | 56 | 56 | 57 |
| Capital Economics | 57 | 60 |  |  |
| **Middle** | **53.5** | **54.7** | **55.7** | **56.5** |

## If the dollar does something else

In November 2026 a dollar cost 54.9 pounds on the street.

| The dollar | Its price in December 2028 | Food in 2027 | Food in 2028 | Both years |
|---|---|---|---|---|
| Stays the same | 55 pounds | +7% | +5% | +13% |
| Goes where experts expect | 56 pounds | +7% | +7% | +15% |
| Rises with past inflation | 76 pounds | +16% | +15% | +34% |
| Pound crashes | 75 pounds | +12% | +20% | +35% |

The crash is BNP Paribas's currency crisis case, moved onto the middle path.

## How accurate is it?

![Forecast and real rise of food prices for each year](charts/7_backtest.png)

The same method was used on every month since October 2018, with only what was known then. The dollar goes where the IMF expected it at that time. The table shows how far off the forecast was on average, in pounds for food that cost 100 pounds. In calm times the street dollar rose by less than 15% in the period, in a crash by more.

| What the model was told about the dollar | Calm, 3 months | Calm, 12 months | Calm, 24 months | Crash, 3 months | Crash, 12 months | Crash, 24 months |
|---|---|---|---|---|---|---|
| **Goes where the IMF expected it (our method)** | 3 | 9 | 14 | 9 | 37 | 62 |
| Real later dollar | 3 | 4 | 7 | 6 | 18 | 34 |
| Stays the same | 3 | 5 | 9 | 7 | 33 | 63 |
| Rises with past inflation (first version) | 3 | 9 | 21 | 6 | 28 | 53 |
| No model: prices do not change | 4 | 7 | 10 | 12 | 44 | 81 |
| Number of tests | 79 | 57 | 32 | 16 | 29 | 42 |

- **Calm times: a rough guide.** After a year 6 of 10 forecasts were within 10 pounds and 9 of 10 within 15. They were mostly too high.
- **A crash: not reliable.** After a year the forecast was 37 pounds off, almost always too low.
- **At least half of the miss comes from the dollar.** With the real later dollar the same model is much closer.
- **In calm times "prices do not change" was closer** after a year (7 against 9). The IMF expected a weaker pound than came. A dollar that stays the same would have done better too, and that is close to what experts expect now.
- The tests overlap, so they count for far fewer. Parts of the model were chosen with months up to May 2023, so a real forecast could be somewhat worse.
- So the range without a crash at the top is a possibility, not a promise. If today's experts are as far off as the IMF was, it is too narrow.

## Inflation: the last five years and the five before

Prices in Egypt rose by 14.4% a year on average from 2016 to 2020 and by 19.1% from 2021 to 2025, after the war in Ukraine, the supply crisis and the devaluations. The first version let the dollar rise at the average of all ten years, so it carried the crisis into 2028. Forecasters expect less:

| General inflation | July 2026 to June 2027 | July 2027 to June 2028 |
|---|---|---|
| Goldman Sachs | 11.1% | 9.3% |
| IMF | 14.8% | 8.9% |
| S&P | 12.9% | 10.8% |

## Limits

- The range without a crash rests on 67 of 96 past periods of 12 months and 42 of 84 of 24 months. In the others the dollar rose by 15% or more, so a crash is not rare.
- The World Bank's forecast of world food prices was not tested on the past.
- The Reuters poll and the Capital Economics forecast were read in search results and not on the page.
- Food prices are known up to November 2026 and the monthly bank rate up to August 2026.
