# Backtest rules, written before the backtest is run

Date: 26 December 2026. Some choices were changed after the first run (see the [change log](#change-log)).

The model in [model_spec.md](model_spec.md) was fitted to all 151 months. This test asks a harder question: with only the months before a given date, how close would it have come to what food prices did next?

Any later change goes in the log at the bottom, with its reason and the result before and after.

## What this test can and cannot show

- **It is one crisis, not four tests.** The four start dates are at most eight months apart, and their twelve-month windows overlap. All of them contain the float of March 2024.
- **It is not fully blind.** The model sees no later month when it is fitted. But we chose its terms after seeing charts of the whole period, and we had already fitted it to all months. So this test can expose a bad model more easily than it can prove a good one.
- **The weight of vegetables** (0.14 from September 2019) was measured with calm months up to 2026. It defines what is being predicted, and is the same for every method compared.

## The pull between the two dollars

In most crises both dollars rose together. The model then knows their joint effect, but can hardly tell how to split it. A small accident in the data can hand nearly everything to one of them, and the prediction suffers when they later move apart.

So for predictions, the model gets extra evidence that both dollars have the same effect. It counts as much as 20 months of data. If the real months say clearly that one dollar matters more, they still win.

This is used **only here**. The verdict on which dollar matters comes from [model_spec.md](model_spec.md), where nothing pulls the two together.

## The two tests

A start date is the last month whose prices are known. The first month predicted is the one after it.

| Test | What the model is given after the start date | Question |
|---|---|---|
| **Scenario** | The real path of both dollars and of world prices | If someone had known the dollar, would they have known food prices? |
| **Forecast** | No real number. Both dollars go where the IMF expected the dollar to go at that time. World prices stay at their last value | Would it have worked as a real forecast? |

Ramadan, Eid and the season are known in advance in both tests. The two tests are always reported apart, and a scenario result is never called a forecast.

**The dollar in the forecast test.** It follows expert forecasts, like the [forecast for 2027 and 2028](forecast_spec.md). Only forecasts that were already published at the start date are used:

- The IMF is the only forecaster here with a long record of old forecasts (`data/reference/imf_past_dollar.csv`). The newest edition at the start date is used.
- Its dollar is an average for an Egyptian fiscal year, July to June, so it is placed in December. Dates less than six months after the start are skipped.
- The bank rate and the street rate each go from their own last known value to the IMF's number, by the same percentage every month. The street rate used here is the one corrected with press quotes up to the start date.

The forecast for 2027 and 2028 uses the middle of six forecasters. That is not possible for these dates, so this test shows how well the method did with one of them.

- **Start dates:** June 2023, August 2023, October 2023, February 2024.
- **Later start dates:** August 2024, February 2025, August 2025. They were added with the third change below, and no prediction had been made for them before. They come after the crisis, so they are reported on their own and do not count in the rule.
- **Horizons:** 1, 3, 6 and 12 months after the start.
- **What is predicted:** the total price change since the start date, in percent.
- **Error:** predicted change minus real change, in percentage points. Averages use the size of the error. **Bias** is the average with its sign: above zero means the prediction was too high.

## What is compared

| Method | How it predicts |
|---|---|
| **Main: both dollars** | The main model with corrected gold and the pull described above, fitted again on the months up to the start date. In the forecast test, only press quotes up to the start date are used |
| The same with raw gold | The street rate straight from gold |
| First version of the model | Raw gold and no pull. This was the main method of the first run |
| Street dollar only, official dollar only | The same model with one dollar |
| **No dollar** | The same model without exchange rates |
| **No change** | Prices stay where they are |
| **Last year's trend** | The average monthly change of the last 12 months goes on |

The last three are the baselines. The official rate hardly moved between March 2023 and February 2024, so doing better than the official-only model proves little. It is shown, but it does not count in the rule below.

**Outcomes.** Food without vegetables leads, as in the main model. Total food is beside it. The four item groups (urban prices) come second. For these, the real change is the average over the items that have a price in both months, and more than half of the items must have one.

## The rule

For each test, on food without vegetables with the main method, the average error over the four start dates is compared with each of the three baselines at 3, 6 and 12 months:

- **"Helped":** smaller than all three baselines, at all three horizons.
- **"Did not help":** at every one of the three horizons, at least one baseline is as good or better.
- **"Mixed":** anything else. The horizons are then named.

One month ahead is reported but does not count, because one month is mostly noise. The result is published whichever way it falls.

## The 80% range

Each model prediction gets a range that should contain the real price change 80% of the time. Its width comes from two parts:

1. How uncertain the model's coefficients are, with the six-month blocks of the main model.
2. How much prices jump around by themselves. This uses the model's errors in the crisis months it was fitted on, and the link of 0.3 between one month and the next.

The two are added up as variances. The square root is then multiplied by a factor, one for each horizon. The factors come from made-up prices with the real exchange rates, as in `simulate.py`: the largest one needed when only the official dollar matters, only the street dollar, both, or neither, rounded up to the next 0.05. They are set before the real prices are read.

In the forecast test the range does **not** include the chance that the dollar moves differently from the IMF's forecast. If the dollar jumps, the real price can easily fall outside it. The text beside the result says so.

We report how many of the 16 outcomes (four start dates, four horizons) fell inside. They overlap, so 16 is not 16 separate tests, and a count far from 13 is a warning rather than a proof.

## How often the rule is wrong

The same made-up prices show how often the scenario rule says "helped" when no dollar matters, and how often when one does. They rise by 0.8 points a month on their own, about 10% a year, so that the trend has something to follow. Both numbers are published beside the result.

Rounded results of that rehearsal, for the main method:

| True state of the made-up prices | "Helped" | "Mixed" | "Did not help" |
|---|---|---|---|
| Only one dollar matters, effect 0.35 | 29–37% | 44–46% | 19–25% |
| Both matter equally, 0.5 together | 17% | 48% | 35% |
| Neither matters | 7% | 38% | 56% |

So "helped" would be fairly strong evidence, because it is rare when no dollar matters. **"Mixed" and "did not help" would be weak evidence**, because both are common even when the model is right. One crisis is a short test.

A softer rule was tried before the first run: compare the average over the three horizons instead of each one. It said "helped" in 37% to 57% of runs when a dollar mattered, but also in about 20% when none did. It was rejected.

## Change log

### 26 December 2026, after the first run: better dollar data and a steadier model

The first run used raw gold and no pull. Its results had been seen when these changes were made, so this section says how they were chosen.

**1. Corrected gold leads instead of raw gold.** The reason comes from the dollar data, not from food prices: press quotes show that gold ran 20% above the street dollar in April 2023, and 7% to 9% above it in the months around it. The first start date is June 2023, so those wrong months sat right before it. The version with raw gold is still shown.

**2. The pull of 20 months.** Fifteen versions of the model were compared, on two things that do not include the test period: made-up prices, and real food prices up to May 2023 (start dates from January 2018 to November 2022). Average error over 3, 6 and 12 months, in points, with the real dollar given:

| Version | Made-up prices | Real, starts 2018 to 2021 | Real, starts December 2021 to 2022 |
|---|---|---|---|
| First version | 7.6 | 3.6 | 14.5 |
| Pull of 5 months | 7.4 | 3.4 | 14.2 |
| **Pull of 20 months** | **7.2** | **3.3** | **13.8** |
| Pull of 80 months | 7.3 | 3.2 | 13.3 |
| Both dollars forced to be equal | 7.7 | 3.1 | 13.0 |
| No season terms | 7.6 | 4.7 | 16.2 |
| No world price | 7.6 | 3.9 | 13.6 |
| Crisis months count less | 7.6 | 3.7 | 15.1 |

A pull of 20 did best on the made-up prices and helped in every made-up case, also when only one dollar matters. Stronger pulls look better on the real months before 2023, but there both dollars moved together, so those months cannot show the harm. This comparison came from a throwaway script.

**Before and after**, average error in points for food without vegetables:

| Method | Dollar known: 3, 6, 12 months | Dollar unknown: 3, 6, 12 months |
|---|---|---|
| First version (before) | 5.0, 6.8, 3.0 | 5.8, 15.1, 17.4 |
| Pull only, raw gold | 4.9, 7.7, 3.8 | 5.1, 14.1, 16.5 |
| **Pull and corrected gold (after)** | 4.8, 6.7, 3.4 | 5.0, 14.0, 16.4 |

So the changes did little here. With the dollar known, the error is about the same: a little smaller at 3 and 6 months, a little larger at 12. With the dollar unknown it is about one point smaller. The answers of the rule did not change: "mixed" and "did not help". The changes stay because of how they were chosen. Picking the version that looks best on the test itself would make the test worthless.

The street dollar alone came closer than the main model at 3 and 6 months, and equally close at 12. That fits the verdict in M3. It does not lead here, because we only know this after seeing the result.

**3. The chart shows two periods instead of four start dates.** The three tests that start in 2023 are averaged, all of them. The test from February 2024 stands alone, because the bank rate was freed the month after, and prices behaved differently. Averaging it with the others would hide that. No test was left out.

### 26 December 2026, second change: the unknown dollar follows inflation

Until now the forecast test kept both dollars at their last value. That is a poor guess for a country where prices rose by 10% or more in most years since 2010, so they now rise at the average inflation of the last 10 full years, as described above.

The number of years was fixed before the test was run again. We expected the guesses from 2023 to get closer, because they were too low, and the one from February 2024 to get worse, because it was already too high. The scenario test does not change.

**Before and after**, dollar estimated, food without vegetables, main method:

| | Average error at 3, 6, 12 months | 12-month guess, starts in 2023 | 12-month guess, February 2024 |
|---|---|---|---|
| Dollar stays still (before) | 5.0, 14.0, 16.4 | +9%, +8%, +9% | +16% |
| **Dollar follows inflation (after)** | 4.6, 13.0, 13.9 | +15%, +14%, +15% | +24% |
| What happened | | +30%, +26%, +25% | +6% |

Both expectations came true. The average error is smaller, but the answer of the rule is still "did not help": at 12 months the same model without a dollar was closer (10.6 points).

The main reason is that the real dollar did not move steadily. In the 12 months after the 2023 starts the bank rate rose 55% to 59%, while the street rate rose 10% to 20%. After February 2024 the bank rate rose 64% and the street rate fell 18%.

The number of years matters little. Averages of 1, 3, 5 and 20 years give an error of 14.0 to 15.8 points at 12 months, against 13.9 with 10 years. This was looked at afterwards, in a throwaway script, and nothing was changed because of it.

### 26 December 2026, third change: the bank dollar catches up with the street dollar

The aim was a smaller error. Everything below was compared only on months up to May 2023 and on made-up prices, before the test was run again.

**How small can the error get?** Food prices also move for reasons that no dollar explains. Up to May 2023 the size of that noise was 1.1 points a month in calm months and 2.5 in crisis months. Even a perfect model, which knows the true effect and the later dollar, would then miss by this much on average (made-up prices):

| | 3 months | 6 months | 12 months |
|---|---|---|---|
| Calm months | 2.1 | 3.2 | 4.6 |
| Crisis months | 4.7 | 7.1 | 10.4 |

With the dollar known, the model is already at that level. An error of 1 or 2 points after a year is out of reach for any honest model of these prices.

**The food model does not change.** Twenty other versions were compared: longer effects, recent months counting more, averages of several models, following last month's surprise, and a pull back to a long-run level. None was clearly better on the calm years, the crisis of 2022 and the made-up prices together. The best all-round one lowered the error by about 1%, which is not worth another part in the model.

**The estimate of the dollar does change.** Average miss of the estimate itself, in percent, for start months from October 2015 with a gap above 5%:

| Estimate of the bank dollar | 3 months | 6 months | 12 months |
|---|---|---|---|
| Stays still | 16.1 | 30.2 | 47.9 |
| Rises with inflation (second change) | 15.3 | 27.2 | 42.4 |
| **Also catches up with the street dollar in 3 months** | 13.7 | 16.2 | 30.0 |

Closing the gap in 1, 3 or 6 months gave nearly the same result, and 12 months was worse at the start. Most of these months belong to only two crises, 2016 and 2022.

We expected the guesses from 2023 to rise again and get closer, and the one from February 2024 to get even further off, because the street dollar fell after that date.

**Before and after**, dollar estimated, food without vegetables, main method:

| | Average error at 3, 6, 12 months | 12-month guess, starts in 2023 | 12-month guess, February 2024 |
|---|---|---|---|
| Inflation only (before) | 4.6, 13.0, 13.9 | +15%, +14%, +15% | +24% |
| **Inflation and catching up (after)** | 7.9, 12.2, 10.8 | +22%, +24%, +25% | +40% |
| What happened | | +30%, +26%, +25% | +6% |

Both expectations came true. The error is smaller at 6 and 12 months and larger at 3, because nobody can tell the month of the jump: after the 2023 starts the bank rate caught up months later than the estimate assumes. The answer of the rule is still "did not help": at 12 months the same model without a dollar was about as close (10.6 points).

**The three later dates.** With the dollar known, the average error was 2.4, 2.7 and 2.6 points at 3, 6 and 12 months. That is the best evidence so far that the link between the dollar and food holds, because nothing was chosen with these months in mind. With the dollar estimated it was 1.3, 3.4 and 10.4: the dollar did not keep rising with inflation in that time, so those guesses were too high. Guessing "no change" was off by 3.5 points at 12 months.

### 26 December 2026, fourth change: the unknown dollar follows expert forecasts

The forecast for 2027 and 2028 now takes the dollar from expert forecasts. The accuracy test has to test the same method, so its estimated dollar changes too. The model and the test with the known dollar stay the same.

**What was known before this run.** A check of past IMF forecasts from many start months had been run for [forecast_spec.md](forecast_spec.md). It showed larger misses than the inflation rule when crashes are counted. So we did not expect this change to make the average error smaller. We expected the guesses from 2023 to get worse, because the IMF expected 34 to 44 pounds for a dollar and not 50, and the one from February 2024 to get closer.

**Before and after**, food without vegetables, main method:

| | Average error at 3, 6, 12 months | 12-month guess, starts in 2023 | 12-month guess, February 2024 | Three later dates, error at 12 months |
|---|---|---|---|---|
| Inflation and catching up (before) | 7.9, 12.2, 10.8 | +22%, +24%, +25% | +40% | 10.4 |
| **Expert forecasts (after)** | 4.6, 12.7, 12.3 | +8%, +8%, +17% | +7% | 8.2 |
| What happened | | +30%, +26%, +25% | +6% | |

Both expectations came true. Over all seven dates the error at 12 months is about the same as before (10.5 against 10.6 points). The answer of the rule is still "did not help". Experts do better in calm times and worse before a crash.

### 26 December 2026, fifth change: another accuracy chart

The accuracy chart in the README showed only the four start dates of this test, and all of them lie in one crisis. It said nothing about calm years. It now shows one forecast for each year since 2019, and the average miss over every month since October 2018 ([forecast.md](forecast.md#how-accurate-is-it)). Nothing in this test changed. Its own chart is the one by month.
