# Model results: which dollar, how much, how fast

26 December 2026, run `73622bbae834`. I wrote and committed the [rules](model_spec.md) before the model saw any real food price, then ran it once. All the numbers are in the table `results.fct_model_result`.

## The short answer

1. **Which dollar?** Food prices lean towards the street dollar. The official dollar may matter just as much.
2. **How much?** When both dollars go up 20%, food goes up about 11% within six months, with a range of 6% to 18%.
3. **How fast?** Most of it comes early: about 9 of the 11 points are there two months after the dollar's jump.

I'm much surer of the second answer than of the first.

## The main numbers

An effect of 0.57 means that food goes up 0.57% when the dollar goes up 1%. I widened the ranges until they held the true value 95% of the time on made-up prices. I worked out the street dollar from gold, in two versions: gold alone, and gold corrected with press quotes.

| Effect after six months | Gold alone | Corrected gold |
|---|---|---|
| **Food without vegetables (main result)** | | |
| Both dollars together | **0.57** (0.33 to 0.81) | **0.60** (0.31 to 0.89) |
| Street dollar | 0.45 (0.09 to 0.81) | 0.44 (0.04 to 0.85) |
| Official dollar | 0.12 (−0.21 to 0.45) | 0.15 (−0.19 to 0.50) |
| Street minus official | 0.33 (−0.31 to 0.96) | 0.29 (−0.39 to 0.97) |
| **All food** | | |
| Both dollars together | 0.56 (0.32 to 0.80) | 0.59 (0.31 to 0.87) |
| Street dollar | 0.38 (0.03 to 0.73) | 0.38 (−0.01 to 0.76) |
| Official dollar | 0.18 (−0.12 to 0.49) | 0.21 (−0.10 to 0.52) |

About 78% of the combined effect comes in the month of the change and the two after it (67% to 94%, a range that is somewhat too narrow).

## Why the verdict is only "leans"

The street dollar's effect is above zero with both gold versions, and the official dollar's is not. But the range of the difference between them includes zero. My rules call that a lean, not a win. A lean is weak evidence: in the simulation it also appeared in up to 46% of runs where both dollars mattered equally.

The size of the lead depends on one episode, the street surge before the float of March 2024:

| Left out | Street | Official | Lead of the street dollar |
|---|---|---|---|
| Nothing | 0.45 / 0.44 | 0.12 / 0.15 | 0.33 / 0.29 |
| February 2024 | 0.33 / 0.30 | 0.21 / 0.26 | 0.12 / 0.04 |
| September 2023 to February 2024 | 0.34 / 0.32 | 0.21 / 0.24 | 0.12 / 0.08 |

Each cell shows gold alone, then corrected gold. Without those months both dollars are above zero, and the street dollar is only slightly ahead. If I leave out October 2022 to August 2023, or March to October 2024, neither dollar is clearly above zero by itself. With corrected gold, leaving out November 2016 to June 2017 does the same, but only just.

All food gives the same lean with gold alone. With corrected gold it is too noisy to answer.

## What holds in every check

The effect of both dollars together stayed between 0.48 and 0.66 in every check that used both dollars, and its range was always above zero. I left out each crisis in turn, started in 2016, used seven separate months, used month dummies, added the diesel price, and changed the weight of vegetables.

Prices did not move before the dollar did. The test for that found effects of about zero (−0.02 to 0.01) for both dollars.

**What if you only watch the bank rate?** A model with the official dollar alone finds 0.35 after six months, and its range includes zero (−0.06 to 0.77). That's smaller and less certain than the 0.57 to 0.60 with both dollars.

## By food

With both dollars up 20%, the best guess goes from 9% for oils and sugar to 13% for meat. The gaps between foods are smaller than their ranges, so this is not a ranking. The full table is in the [notes on the what-if tool](what_if.md#the-answers-for-a-dollar-that-goes-up-20).

I couldn't show that imported items react more than local ones. The local group has only tomatoes and potatoes, and their prices jump too much from month to month.

The items made from imports react the most, with 0.79 and 0.84. My rules ask for a check on anything above 0.8, so I checked the second number. No single month moves it by more than 0.08, so it stands. Still, I tested ten groups, and one can look strong by luck.

## Compared with published studies

Published studies find about 0.25 for food after six months, and 0.43 to 0.53 after a year or more. This model finds more after six months. Its official-only version gives 0.35 after six months and 0.48 after twelve, close to the published yearly numbers. The studies cover other years and control for other things, so this is a rough comparison.

## Limits

- **Moved with, not caused by.** Devaluations came together with fuel rises, taxes and shortages. The street dollar also reacts to fear of inflation.
- **Few crises.** There are 151 months but only a handful of devaluations.
- **The street dollar is an estimate** from gold. It ran about 20% too high in April 2023.
- **I had seen part of the answer before.** My charts already favoured the street dollar in the last crisis, so this isn't an independent discovery. The model adds the size, the range and the checks.
- **Big rises only.** It says nothing about small moves, or about a dollar that goes down.
- **Six months is not the end.** A slower effect would be missed in part.

Forecasting is harder, because nobody knows the future dollar. The [accuracy test](forecast.md#how-accurate-is-it) shows how far off it was.
