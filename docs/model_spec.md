# Model rules, written before the model is run

Date: 26 December 2026. Status: approved on 26 December 2026. Two rules were improved the same day, before the model had seen any real food price (see the [change log](#change-log)).

This file fixes how the model works and what its results will be allowed to say. It is committed before the model sees real food prices. Any later change goes in the log at the bottom, with its date, its reason, and the result before and after.

## The questions

1. **Which dollar?** Do Egypt's food prices move with the official rate, the street rate, or both?
2. **How much?** If the dollar costs 1% more, how much does food rise within about six months?
3. **How fast?** How much of that rise comes in the month of the change and the two after it?

## What we already know

These rules are not blind. We had seen all of this before writing them:

- **A pilot on World Food Programme prices.** It used nine items, which that programme copies from CAPMAS, and a rough street rate. The six-month effect was 0.38 for the official rate (range 0.08 to 0.69) and 0.66 for the street rate (0.48 to 0.84). Given the real exchange rates after August 2023, the street version came closer to what prices did. The pilot is replaced by this model and will not be quoted as a result.
- **The charts in release 1.** They favour the street dollar in the last crisis:

| Period | Official dollar | Street dollar | Food |
|---|---|---|---|
| February to October 2016 | +13.5% | +80.4% | +15.1% |
| February 2022 to February 2025 | +222% | +220% | +150% |
| March 2023 to February 2024 | +0.1% | +67.3% | +41.4% |
| February to December 2024 | +63.8% | −17.1% | +1.7% |

- **February 2024.** Food rose 15.9% in that one month.
- **After the March 2024 float.** Food was nearly flat from March to June 2024.
- **Published studies.** They put the effect on food at about 0.25 after six months, and 0.43 to 0.53 after a year or more. One study that includes both rates finds 0.53 for the official rate and 0.46 for the street premium after twelve months.

So a result in favour of the street dollar would not be a surprise, and it would not be an independent discovery. The model adds a size, a range, and a test of whether the pattern holds outside the months that suggested it.

To design the model we also measured how much food prices jump around in the 102 calm months, after removing world prices, Ramadan, Eid and the season. In the same months we worked out how much weight vegetables have in the index. No exchange rate was included in either fit. No model with an exchange rate has been run on the rebuilt food index or on the CAPMAS item prices.

## The main model

One regression, estimated by ordinary least squares on 151 monthly changes, February 2014 to August 2026.

**Outcome.** The change in the national food index **without vegetables**, as 100 × the change in its logarithm. The same model is run on total food, and both are always shown.

**Why vegetables come out.** Their prices swing by about 7 points a month with weather and harvests, which hides everything else. Without them, the unexplained noise in calm months falls from about 1.8 to 1.0 points a month. In the design trial this at least doubled the chance of a clear and correct verdict.

The CAPMAS tables we use do not include this index, so we calculate it: (total change − weight × vegetable change) ÷ (1 − weight). The weight is 0.24 up to August 2019 and 0.14 from September 2019, when CAPMAS changed its base year. Both were measured in calm months by comparing the total with its six groups.

**What this choice does to the answer.** Release 1 showed that vegetables rose less than other food from 2022 to 2025. So food without vegetables will probably show a larger effect than total food. Every number from this outcome is therefore labelled "food without vegetables", with the total food number beside it.

**What explains it:**

| Term | Detail | Coefficients |
|---|---|---|
| Official dollar | Two blocks: the sum of the changes in months 0 to 2, and the sum in months 3 to 6 | 2 |
| Street dollar | The same two blocks | 2 |
| World food prices | World Bank food index in dollars, same two blocks | 2 |
| Ramadan | Change in the share of the month's days that fall in Ramadan | 1 |
| Eid al-Adha | Change in the share of the month's days that fall in the four days of Eid | 1 |
| Season | Two pairs of sine and cosine terms (12-month and 6-month cycles) | 4 |
| Constant | | 1 |

Both dollars are monthly averages in pounds per dollar, also as 100 × the change in the logarithm. Month 0 is the month of the price change itself. The six months before February 2014 come from the exchange-rate series, which start in 2010, so no price month is lost.

Ramadan and Eid dates go in `data/reference/ramadan.csv`, as observed in Egypt, each with a source.

**The effects we report.** A block's coefficient applies to each month in it, so the effect after six months is:

- official effect = 3 × first official coefficient + 4 × second official coefficient
- street effect = the same with the street coefficients
- **combined effect** = official effect + street effect. This is the rise in food when both dollars rise together, as they do when there is no gap between them.
- **difference** = street effect − official effect

An effect of 0.30 means a 1% rise in the dollar goes with a 0.30% rise in food. For large moves the formula is `(1 + dollar rise) ^ effect − 1`. A move from 30.9 to 49.5 pounds with an effect of 0.30 gives +15.2%.

### Two versions of the street dollar

The model is always run twice (see [decision record 0002](adr/0002-street-dollar.md)):

- **Raw gold:** the monthly rate worked out from gold, as in release 1.
- **Corrected gold:** the same rate, divided by one plus its average gap to the press quotes.
  - The gap is measured on the days marked `main` in `press_quotes.csv`. It uses that day's Egyptian gold price and the World Bank's gold price for the month.
  - A month with at least one quote uses its own average gap.
  - Months between two quoted months that are no more than three months apart use a straight line between the two gaps.
  - Every other month is left as it is.

In the trial, the April 2023 correction was the largest: 41.6 pounds became 34.8.

## Ranges

Devaluations are rare and prices are noisier in a crisis, so textbook ranges come out too narrow. Ours are built in two steps.

1. **Standard error, in blocks of six months.** Each residual is divided by (1 − its leverage). Then we ask how much the effect would vary if the residuals in each six-month block kept or flipped their sign together. This is a block bootstrap, but the answer has an exact formula, so nothing is drawn at random. The result is averaged over the six possible starting months. The exchange rates stay as they were, because reshuffling them could remove a devaluation.
2. **Widening.** The range is the estimate ± the **widening factor** × the standard error. A textbook 95% range uses 1.96. We use the factor that makes the range contain the true value 95% of the time on simulated prices. Each effect has its own factor.

`src/shelfshock/simulate.py` finds the factors with the real exchange rates and made-up food prices. The made-up noise is set by:

- the calm-month noise measured above, rounded up to 1.1 points a month
- a link of 0.3 between one month's noise and the next (0.11 was measured)
- crisis months (March 2016 to August 2017, and March 2022 to September 2024) that are twice as noisy as calm ones, called the reference case

The factors come from the reference case. Each is the largest one its effect needs in four made-up worlds: only the official dollar matters, only the street dollar, both equally, or neither. It is then rounded up to the next 0.05:

| Effect | Official | Street | Combined | Difference |
|---|---|---|---|---|
| Widening factor | 3.05 | 2.75 | 2.75 | 2.85 |

A model with one dollar uses that dollar's factor for its effect. The terms in the "do prices move first?" test have no factor of their own, so they use the largest of the four.

We tried to break the ranges. They held the true value in at least 93% of runs in every case below:

| Made-up trouble | Lowest share of runs with the true value inside |
|---|---|
| Crisis months 1 to 4 times as noisy | 94% |
| Stronger link between months (0.5) | 93% |
| Only one crisis noisy, four times as much (three versions) | 95% |
| Noise only in months with a big dollar move | 95% |
| A one-month shock of 12 points in February 2024 | 96% |
| Many small extreme months | 98% |

A second method gave ranges about 10% to 15% narrower by assuming that all crisis months are equally noisy. It was rejected: when only the 2024 float was noisy, its ranges held the true value in as few as 75% of runs.

After the real run we measure how noisy crisis months were against calm ones, and the link between months. If crisis months were more than four times as noisy, or the link is above 0.3, the factors are worked out again with the measured values. Each may go up, never down.

"Above zero" below always means that the low end of this widened range is above zero. An effect whose whole range is below zero counts as not above zero, and is checked like any effect over the review mark.

## The verdict

The verdict comes from food without vegetables. First, each version of the street dollar gets its own answer:

| What the ranges show | Answer |
|---|---|
| Both dollars above zero | **"Both matter"**, with both sizes |
| One dollar above zero, and its effect larger than the other's by a margin whose range excludes zero | **"Prices moved with the street dollar"** (or official) |
| One dollar above zero, but the range of the difference includes zero | **"Leans towards the street dollar"** (or official), and we add that the other dollar may matter just as much |
| Neither above zero | **"The data cannot separate them"**, and only the combined effect is reported |

Then the raw and corrected answers are put together:

- Same answer: that is the verdict.
- Same dollar, but one version only leans: the verdict is "leans".
- Anything else: **"Undecided"**, with both answers shown.

Total food goes through the same steps. If it names or leans towards the *other* dollar, the verdict becomes **"Undecided"**. If it is only too noisy to answer, the verdict stands and the text says so.

### Why there is a "leans" answer

The plan named a winner as soon as one dollar was above zero and the other was not. That is a weak test, because one range can just miss zero while the other just clears it. In the design trial on total food, prices followed both dollars equally, and that rule still named a single winner in 14% to 60% of runs.

Asking for a clear difference as well fixes this. With equal effects the full rule then named a clear winner in at most 4% of runs.

**The limit we accept is 5%.** `simulate.py` tests equal effects that add up to 0.35, 0.5 and 0.7. It does so at one, two and three times the noise in crisis months, with both dollars working fast, both working slowly, and with either one slower. Each case has 2,000 runs. It applies the full rule, both versions included, and tries each version as the true street rate. If a clear winner is named in more than 5% of runs in any case, the model is not run on real prices until the rule is fixed and approved again.

### What to expect

Rounded results of `simulate.py`, for food without vegetables. Each range covers both dollars, both versions of the gold rate, and prices that react fast or slowly:

| True state of the made-up prices | Crisis noise | Clear, right dollar | Leans, right dollar | Clear, wrong dollar | Combined effect above zero |
|---|---|---|---|---|---|
| Only one dollar matters, effect 0.35 | same as calm | 53–73% | 25–40% | under 1% | 100% |
| | twice | 20–29% | 36–44% | under 1% | 80–89% |
| | three times | 11–15% | 19–27% | under 1% | 53–64% |
| Neither matters | any | – | – | up to 2.4% | 1–3% |

At twice the noise, the ranges were about ±0.27 for the official effect, ±0.28 for the street effect and ±0.22 for the combined effect. On total food they were about ±0.44, ±0.45 and ±0.35.

Three warnings follow:

- **A clear verdict is still less likely than not**, unless crisis months turn out as calm as normal ones. "Leans", "Undecided" and "the data cannot separate them" are real possible outcomes, and they will be published like any other. The limit is the history itself, not the test. With these regressions, even a perfect test of the difference would find the right dollar in only about 40% of runs at twice the noise, because Egypt had only a handful of devaluations.
- **"Leans" is weak evidence.** With equal effects it still appeared in up to 46% of runs, which is why the label carries its warning.
- **"Leans" is tilted towards the official dollar.** With equal effects it pointed to the official dollar a little more often than to the street dollar (on average 14.7% against 13.3% of runs). A verdict that leans official is weaker evidence than one that leans street.

The 40% limit and the total food ranges came from throwaway scripts. The README will only quote numbers produced by `simulate.py`.

## How much and how fast

- **Size.** The main size is the combined effect, for food without vegetables and for total food side by side. The official and street effects are shown beside it. If the two versions of the street dollar give different sizes, both are shown.
- **Speed.** The share of the combined effect that arrives in months 0 to 2, with the 5th and 95th percentiles from 2,000 random draws of the same six-month blocks, with a fixed seed. These percentiles are not widened, so they are somewhat too narrow, and the text says so. Speed is hidden when the range of the combined effect includes zero. It is never shown for a single item, because many item prices stayed unchanged for long spells before September 2018.
- **Review mark.** If any effect is above 0.8, the data and the most influential months are checked before publishing. The number is still published, with what the check found.

## Groups and items

The same model is run on each group with the same widening factors. Groups get sizes and ranges, but no verdict on which dollar.

- **Index groups (national):** bread and cereals, oils, dairy and eggs, meat, sugar, vegetables.
- **Item groups (urban prices):** imported, made from imports, government-influenced, local. The items are listed in `data/reference/item_map.csv`.

For item groups, the outcome is the average change of the items in the group. A month counts only if more than half of the group's items have a change, and a missing price removes two changes. Missing prices are never filled in. Months left out stay in the calendar, so the six-month blocks do not shift.

The world price for an item group is the average change of its items' own world prices, where they exist. The local group has none, so its model has no world price term. Index groups all use the World Bank food index.

We expect imported items to react more than local ones, and release 1 already showed their prices side by side. This is checked by running the model on the gap between the two groups' monthly changes, with the World Bank food index as the world price.

Ten groups give ten chances of a lucky result. The ranges are not adjusted for this, and the text beside them says so.

## Checks on the main result

Each check changes one thing and is run with raw and corrected gold.

**Period checks.** Leaving out a period removes its food price changes. The exchange-rate changes inside it still count as earlier months for the prices that follow.

1. Leave out one crisis at a time: March–September 2016, November 2016–June 2017, March–September 2022, October 2022–August 2023, September 2023–February 2024 (the street surge), March–October 2024.
2. Leave out February 2024.
3. Start in October 2016. Every exchange-rate change used then comes after the days when the gold source estimated its prices.

**Model checks**

4. Seven separate monthly coefficients for each dollar in place of the two blocks.
5. One dollar at a time, with six, nine and twelve months of lags (blocks 0–2, 3–6, then 7–9 or 7–12).
6. Eleven month dummies in place of the sine and cosine terms.
7. The diesel price, months 0 to 2. Fuel is left out of the main model because devaluations help to cause fuel rises.
8. Blocks of 3 and 12 months for the standard error, each with its own widening factors.
9. A vegetable weight 0.03 higher and 0.03 lower.

**Item checks**

10. "Made from imports" without the cottonseed oil blend. Its price also looks odd in late 2021 (21.0, 25.0, 21.4, 24.0 from October to January). FAO shows the same jump, so it was not corrected.
11. The groups with goods on the government's strategic list, without January to June 2024. In our data these are pasta, the cottonseed oil blend, sugar, rice and fava beans. No source says whether the list was renewed after six months.

**Do prices move first?** The main model is run again with the sum of the next three months' changes in each dollar. If the official term is above zero, food moved before the bank rate did. If the street term is above zero, the street rate may have been following prices or fears of inflation, and that warning goes next to the verdict. In the simulation this test raised a false alarm in at most 4% of runs for each dollar.

**How checks affect the verdict.** They never change it. If the verdict names a dollar, it is marked **"fragile"** when in any period check the other dollar's effect becomes the larger one with both versions of the gold rate. The note says which period is responsible. All checks are published.

The tag is useful but not proof. In the simulation it marked 0% to 3% of correct verdicts, and 4% to 32% of verdicts that named one dollar when both mattered equally. So a missing tag does not prove that a verdict is solid.

**Published studies.** The official-only model is compared with 0.25 after six months, and its twelve-month version with 0.43 to 0.53. The published models differ from ours in period and controls, so this is a rough comparison.

## Wording

- We write "moved with" or "associated with". We never write "caused by". Devaluations came together with fuel rises, taxes and shortages, and the street rate reacts to inflation fears.
- The street dollar is always "as measured by gold".
- Results describe large devaluations. They say nothing about small moves, or about prices falling when the pound gets stronger.
- "Six months" means the month of the change and the six after it. It is not a long-run effect. With these exchange rates, a true effect of 0.35 spread evenly over twelve months showed up as only about 0.23 for its own dollar, with 0.06 credited to the other one.
- There are 151 months but only a handful of crises. The text says so wherever it gives the verdict.

## Order of work

1. This file is approved and committed.
2. `ramadan.csv`, the model code, `simulate.py` and the tests are written. Tests use made-up prices only.
3. `simulate.py` sets the final widening factors and tests the 5% limit. The results are committed. If the largest factor is more than 0.3 away from 3.0, or the limit is broken, work stops for a new decision.
4. The model is run on real prices once, with every check above.
5. Effects, ranges, the verdict and a run ID are saved to `fct_model_result`, in a part of the database that a rebuild does not delete. The run ID ties each result to the code version, the data files and the seed.

**Tests that must pass before step 4:**
- The model finds a known effect of 0.35 in made-up prices, on average within 0.03.
- In the reference case, the widened ranges contain it in 93% to 99% of runs. The plan said 93% to 97%, but the factors are rounded up and cover four made-up worlds, so some ranges are slightly too wide.
- With equal effects, a clear winner is named in no more than 5% of runs.
- An effect of 0.30 on a move from 30.9 to 49.5 gives +15.2%.
- A missing month removes two monthly changes.

## Change log

Both changes were made on 26 December 2026, after the rules were approved and before the model was run on real food prices. They were chosen on made-up prices only. So "before" and "after" below are simulation results, not answers about Egypt.

### 1. Each effect has its own widening factor

**Reason.** One shared factor of 3.0 was set by the official effect, which needs the widest range. The street, combined and difference ranges were wider than they had to be, and that cost clear verdicts.

**Before and after**, on the same made-up prices, with only one dollar mattering. The clear verdicts are averages over both dollars, both gold versions, and fast and slow prices:

| | One factor (3.0) | Own factors |
|---|---|---|
| Clear and right, crisis months as calm as others | 62% | 66% |
| Clear and right, twice as noisy | 22% | 25% |
| Clear and right, three times as noisy | 11% | 13% |
| Clear winner with equal effects, worst case (limit: 5%) | 3.5% | 4.0% |

The gain is small. Most of the difficulty comes from the few crises in the data, so no fair test can remove it.

**Tried and rejected:**
- Shorter windows and weights that shrink with time. They find more winners when prices react fast. But they named a false winner in 7% to 24% of runs when one dollar worked more slowly.
- Adding price months from 2010 to 2013. This gained about one point.
- Giving crisis months less weight. No real gain.
- A smaller factor for the difference. False winners went over the 5% limit.

### 2. The "fragile" tag needs both gold versions, and only looks at the lead

**Reason.** The old tag was set off by either gold version, and also when the effect fell below half its size. The verdict itself needs both versions to agree, so the tag was easier to set off than the verdict was to reach. The half-size part told almost nothing: it marked correct verdicts nearly as often as wrong ones.

| Share of named verdicts marked | Before | After |
|---|---|---|
| One dollar matters and is named (false alarm) | 1–9% | 0–3% |
| Both matter equally but one is named (caught) | 13–48% | 4–32% |

This is a trade. False alarms fall by more than half, and the tag also catches fewer of the verdicts it should catch. The "before" run did not include slow prices for the first row, and the "after" run does.
