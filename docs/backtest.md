# Backtest: how close would the model have come?

Written by `src/shelfshock/backtest.py`. Do not edit by hand. The rules were set first, in [backtest_spec.md](backtest_spec.md).

The model is fitted only on the months up to a start date, and then predicts the next 12. This is **one crisis, not four separate tests**: the four windows overlap, and all contain the float of March 2024.

It was tested in two ways:

1. **Dollar known.** The model gets the bank rate, the street rate and world food prices of those 12 months, and works out food prices from them. This asks whether it links the dollar to food correctly. (The rules call it the scenario test.)
2. **Dollar from experts.** Nobody knows the later dollar, so both dollars go where the IMF expected it at that time. World prices stay the same. This is the method of the [forecast for 2027 and 2028](forecast.md), but with one forecaster in place of six. (The rules call it the forecast test.)

Pounds for a dollar that the IMF expected, by start date: June 2023: 33 by December 2023; August 2023: 36 by December 2024; October 2023: 44 by December 2024; February 2024: 44 by December 2024; August 2024: 58 by December 2025; February 2025: 55 by December 2025; August 2025: 54 by December 2026.

![The guess and the real price, month by month](charts/detail/backtest_by_month.png)

These few dates are a strict test of one crisis. How far off the forecast was on every month since 2018 is in [forecast.md](forecast.md#how-accurate-is-it).

| Test | Answer, for food without vegetables | Real prices inside the 80% range |
|---|---|---|
| 1. Dollar known | Mixed: the model beat all three baselines at 6 and 12 months, but not at 3 months. | 14 of 16 |
| 2. Dollar from experts | The model did not help: at 3, 6 and 12 months a simpler method was as good or better. | 13 of 16 |

In test 2 the range leaves out the chance that the dollar moves differently, so misses are to be expected there.

## Test 1, dollar known: we give the model the later dollar

Average size of the error, in percentage points. Food without vegetables:

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 1.8 | 4.8 | 6.7 | 3.4 |
| The same with raw gold | 1.8 | 4.9 | 7.7 | 3.8 |
| First version of the model | 1.8 | 5.0 | 6.8 | 3.0 |
| Street dollar only | 1.5 | 3.6 | 2.9 | 3.4 |
| Official dollar only | 2.3 | 7.9 | 15.3 | 11.4 |
| No dollar | 1.3 | 4.0 | 10.1 | 10.4 |
| No change | 1.3 | 3.4 | 14.6 | 21.9 |
| Last year's trend | 2.8 | 10.3 | 13.1 | 39.9 |

Bias (above zero: predicted too high):

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | +0.8 | +3.2 | −1.1 | +2.8 |
| The same with raw gold | +0.1 | +1.7 | −3.2 | −0.7 |
| First version of the model | +0.1 | +1.6 | −3.9 | −2.6 |
| Street dollar only | +0.9 | +3.6 | +1.3 | −3.4 |
| Official dollar only | +0.6 | +3.2 | −2.0 | +10.3 |
| No dollar | −0.2 | +0.9 | −5.3 | −3.9 |
| No change | −1.3 | −2.5 | −14.0 | −21.9 |
| Last year's trend | +2.8 | +10.3 | +13.1 | +39.9 |

## Test 2, dollar from experts: what the IMF expected at that time

Average size of the error, in percentage points. Food without vegetables:

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 1.5 | 4.6 | 12.7 | 12.3 |
| The same with raw gold | 1.7 | 4.9 | 13.5 | 13.9 |
| First version of the model | 1.9 | 5.6 | 14.0 | 15.1 |
| Street dollar only | 1.6 | 4.5 | 12.2 | 17.3 |
| Official dollar only | 1.1 | 3.8 | 12.1 | 13.4 |
| No dollar | 1.3 | 3.9 | 10.1 | 10.6 |
| No change | 1.3 | 3.4 | 14.6 | 21.9 |
| Last year's trend | 2.8 | 10.3 | 13.1 | 39.9 |

Bias (above zero: predicted too high):

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | +0.6 | +1.4 | −7.4 | −11.8 |
| The same with raw gold | −0.0 | +0.0 | −9.5 | −13.9 |
| First version of the model | +0.1 | +0.4 | −9.4 | −15.1 |
| Street dollar only | +1.2 | +1.8 | −8.5 | −17.3 |
| Official dollar only | −0.3 | +0.8 | −5.7 | −2.6 |
| No dollar | −0.2 | +1.0 | −5.6 | −4.3 |
| No change | −1.3 | −2.5 | −14.0 | −21.9 |
| Last year's trend | +2.8 | +10.3 | +13.1 | +39.9 |

## Each start date, 12 months ahead

Food without vegetables, main model, change since the start:

| Start | What happened | Guess, dollar known | 80% range | Guess, dollar from experts |
|---|---|---|---|---|
| June 2023 | +30% | +29% | +9% to +52% | +8% |
| August 2023 | +26% | +28% | +9% to +51% | +8% |
| October 2023 | +25% | +27% | +8% to +49% | +17% |
| February 2024 | +6% | +14% | −6% to +39% | +7% |

## Three later dates, after the crisis

These were tested for the first time after the rules were final. They do not count in the answers above. Real prices inside the 80% range: 12 of 12 with the dollar known, 12 of 12 with the dollar from experts.

| Start | What happened | Guess, dollar known | 80% range | Guess, dollar from experts |
|---|---|---|---|---|
| August 2024 | +6% | +7% | −10% to +28% | +14% |
| February 2025 | +1% | +3% | −13% to +23% | +13% |
| August 2025 | +3% | +8% | −10% to +29% | +9% |

Average size of the error, dollar known:

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 1.1 | 2.4 | 2.7 | 2.6 |
| The same with raw gold | 1.1 | 2.3 | 2.8 | 3.1 |
| First version of the model | 1.3 | 2.6 | 3.2 | 2.8 |
| Street dollar only | 1.5 | 3.0 | 3.5 | 3.0 |
| Official dollar only | 0.5 | 0.7 | 2.9 | 7.4 |
| No dollar | 1.0 | 2.4 | 6.1 | 13.9 |
| No change | 1.5 | 1.8 | 3.9 | 3.5 |
| Last year's trend | 1.0 | 2.5 | 3.1 | 9.1 |

Average size of the error, dollar from experts:

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 0.9 | 1.5 | 2.8 | 8.2 |
| The same with raw gold | 0.9 | 1.4 | 3.0 | 8.4 |
| First version of the model | 1.0 | 1.7 | 3.2 | 8.2 |
| Street dollar only | 1.3 | 2.1 | 3.4 | 8.1 |
| Official dollar only | 0.4 | 1.0 | 4.3 | 10.5 |
| No dollar | 0.9 | 2.1 | 6.1 | 13.8 |
| No change | 1.5 | 1.8 | 3.9 | 3.5 |
| Last year's trend | 1.0 | 2.5 | 3.1 | 9.1 |

## Total food and item groups

Average size of the error, in percentage points. Item prices are urban.

**Total food, dollar known**

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 2.4 | 5.2 | 7.8 | 5.5 |
| The same with raw gold | 2.5 | 5.5 | 8.6 | 5.2 |
| First version of the model | 2.5 | 5.8 | 8.5 | 5.1 |
| Street dollar only | 2.2 | 4.6 | 2.1 | 3.3 |
| Official dollar only | 2.8 | 9.0 | 15.2 | 12.4 |
| No dollar | 2.0 | 4.6 | 9.8 | 11.2 |
| No change | 1.6 | 5.0 | 14.8 | 22.7 |
| Last year's trend | 2.6 | 9.8 | 13.4 | 41.6 |

**Total food, dollar from experts**

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 2.1 | 5.7 | 12.2 | 13.3 |
| The same with raw gold | 2.3 | 6.0 | 12.9 | 14.4 |
| First version of the model | 2.4 | 6.5 | 13.3 | 13.4 |
| Street dollar only | 2.3 | 5.4 | 11.9 | 16.0 |
| Official dollar only | 1.7 | 4.9 | 11.8 | 14.5 |
| No dollar | 2.0 | 4.6 | 9.8 | 11.6 |
| No change | 1.6 | 5.0 | 14.8 | 22.7 |
| Last year's trend | 2.6 | 9.8 | 13.4 | 41.6 |

**Items: government influenced, dollar known**

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 5.2 | 14.2 | 19.9 | 9.5 |
| The same with raw gold | 5.7 | 14.4 | 21.5 | 8.4 |
| First version of the model | 5.7 | 14.1 | 21.3 | 8.5 |
| Street dollar only | 4.5 | 6.3 | 8.5 | 4.9 |
| Official dollar only | 5.9 | 20.7 | 29.2 | 17.2 |
| No dollar | 5.1 | 12.4 | 20.5 | 11.9 |
| No change | 6.2 | 15.1 | 31.0 | 24.6 |
| Last year's trend | 5.8 | 14.7 | 15.8 | 57.1 |

**Items: government influenced, dollar from experts**

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 5.2 | 15.0 | 28.4 | 17.1 |
| The same with raw gold | 5.5 | 15.1 | 29.2 | 19.4 |
| First version of the model | 5.5 | 14.9 | 29.0 | 19.3 |
| Street dollar only | 5.7 | 15.8 | 29.3 | 21.0 |
| Official dollar only | 5.3 | 14.6 | 26.6 | 17.6 |
| No dollar | 5.1 | 12.3 | 21.6 | 11.6 |
| No change | 6.2 | 15.1 | 31.0 | 24.6 |
| Last year's trend | 5.8 | 14.7 | 15.8 | 57.1 |

**Items: imported, dollar known**

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 2.0 | 5.9 | 11.7 | 6.0 |
| The same with raw gold | 1.5 | 4.5 | 11.1 | 4.8 |
| First version of the model | 1.3 | 4.3 | 8.6 | 3.8 |
| Street dollar only | 1.9 | 5.6 | 8.1 | 4.8 |
| Official dollar only | 1.9 | 10.8 | 20.9 | 17.0 |
| No dollar | 1.2 | 6.2 | 17.3 | 11.2 |
| No change | 0.9 | 8.0 | 25.7 | 23.3 |
| Last year's trend | 3.9 | 12.8 | 20.6 | 55.7 |

**Items: imported, dollar from experts**

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 2.1 | 7.4 | 20.9 | 14.8 |
| The same with raw gold | 1.5 | 7.0 | 21.9 | 16.6 |
| First version of the model | 1.8 | 8.0 | 22.8 | 16.5 |
| Street dollar only | 2.4 | 6.5 | 20.7 | 17.2 |
| Official dollar only | 0.9 | 7.2 | 20.1 | 15.8 |
| No dollar | 1.2 | 6.4 | 17.6 | 12.4 |
| No change | 0.9 | 8.0 | 25.7 | 23.3 |
| Last year's trend | 3.9 | 12.8 | 20.6 | 55.7 |

**Items: local, dollar known**

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 15.1 | 34.8 | 38.2 | 44.4 |
| The same with raw gold | 14.7 | 33.6 | 37.1 | 43.2 |
| First version of the model | 15.0 | 33.1 | 35.9 | 36.7 |
| Street dollar only | 11.1 | 31.5 | 41.7 | 50.4 |
| Official dollar only | 14.7 | 32.7 | 38.2 | 43.2 |
| No dollar | 11.5 | 30.2 | 40.2 | 52.8 |
| No change | 14.1 | 57.2 | 53.3 | 56.6 |
| Last year's trend | 15.2 | 57.5 | 64.6 | 46.9 |

**Items: local, dollar from experts**

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 11.8 | 30.7 | 34.1 | 54.6 |
| The same with raw gold | 11.3 | 31.0 | 30.7 | 55.1 |
| First version of the model | 10.1 | 29.9 | 18.8 | 53.0 |
| Street dollar only | 11.6 | 31.6 | 42.7 | 56.1 |
| Official dollar only | 12.1 | 30.6 | 38.6 | 55.9 |
| No dollar | 11.5 | 30.2 | 40.2 | 52.8 |
| No change | 14.1 | 57.2 | 53.3 | 56.6 |
| Last year's trend | 15.2 | 57.5 | 64.6 | 46.9 |

**Items: made from imports, dollar known**

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 2.9 | 7.8 | 13.5 | 5.8 |
| The same with raw gold | 3.1 | 7.3 | 14.0 | 6.3 |
| First version of the model | 2.9 | 7.2 | 12.2 | 4.1 |
| Street dollar only | 2.3 | 6.9 | 7.1 | 6.2 |
| Official dollar only | 3.3 | 12.4 | 25.1 | 19.8 |
| No dollar | 2.0 | 6.0 | 18.3 | 12.8 |
| No change | 0.6 | 5.4 | 24.6 | 19.9 |
| Last year's trend | 3.9 | 14.3 | 22.4 | 47.5 |

**Items: made from imports, dollar from experts**

| Method | 1 month | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Main: both dollars** | 2.5 | 6.5 | 21.7 | 14.9 |
| The same with raw gold | 2.7 | 6.9 | 22.9 | 16.6 |
| First version of the model | 2.9 | 7.9 | 23.5 | 15.9 |
| Street dollar only | 2.7 | 6.2 | 20.9 | 20.0 |
| Official dollar only | 1.7 | 5.4 | 21.8 | 17.0 |
| No dollar | 2.0 | 6.0 | 18.4 | 12.7 |
| No change | 0.6 | 5.4 | 24.6 | 19.9 |
| Last year's trend | 3.9 | 14.3 | 22.4 | 47.5 |

- items: local, 3 months: 3 of 4 start dates. The others have too few prices.

## How far to trust the answer

On made-up prices the rule for test 1 said "helped" in 7% of runs when no dollar mattered, and in 17–37% when one or both did. It said "did not help" in 19–35% of runs when a dollar did matter. So "helped" is fairly strong evidence, while "mixed" and "did not help" are weak evidence.

The model's terms were chosen after seeing charts of this period, so the test is not fully blind.

Factors of the 80% range at 1, 3, 6 and 12 months: 1.35, 1.40, 1.40, 1.30.
