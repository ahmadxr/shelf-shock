# What the model can and cannot find

Written by `src/shelfshock/simulate.py`. Do not edit by hand.

The exchange rates are real and the food prices are made up, so the right answer is known. Each verdict case has 2,000 runs and each range case 20,000. The rules being tested are in [model_spec.md](model_spec.md).

**Marks missed:** none.

## Ranges

Widening factors, rounded up to the next 0.05. The main model uses blocks of six months.

| Block length | Official | Street | Combined | Difference |
|---|---|---|---|---|
| 3 months | 2.75 (needed 2.74) | 2.60 (needed 2.56) | 2.65 (needed 2.62) | 2.65 (needed 2.63) |
| 6 months | 3.05 (needed 3.01) | 2.75 (needed 2.71) | 2.75 (needed 2.75) | 2.85 (needed 2.85) |
| 12 months | 3.50 (needed 3.46) | 3.05 (needed 3.01) | 3.05 (needed 3.01) | 3.30 (needed 3.25) |

Lowest share of runs in which a range held the true value:

| Made-up noise | Lowest share |
|---|---|
| Crisis months as calm as others | 96% |
| Crisis months 2 times as noisy | 95% |
| Crisis months 3 times as noisy | 94% |
| Crisis months 4 times as noisy | 94% |
| Stronger link between months (0.5) | 93% |
| Only October 2022 to February 2024 noisy, 4 times | 98% |
| Only November 2016 to May 2017 noisy, 4 times | 97% |
| Only March to October 2024 noisy, 4 times | 95% |
| Noise only in months with a big dollar move, 3 times | 95% |
| A one-month shock of 12 points in February 2024 | 96% |
| Many small extreme months | 98% |

## A known effect of 0.35

Average effects found:

| Put in | Official | Street | Combined |
|---|---|---|---|
| Only the official dollar, months 0 to 6 | 0.34 | 0.01 | 0.35 |
| Only the street dollar, months 0 to 6 | -0.01 | 0.36 | 0.35 |
| Only the official dollar, evenly over 12 months | 0.19 | 0.04 | 0.23 |
| Only the street dollar, evenly over 12 months | 0.06 | 0.23 | 0.30 |

## The verdict

With equal effects, a clear winner was named in at most **4.0%** of runs (limit: 5%).

| True state | Crisis noise | Clear, right | Leans, right | Clear, wrong | Leans, wrong | Combined effect above zero |
|---|---|---|---|---|---|---|
| Only the official dollar, 0.35 | same as calm | 64–69% | 27–32% | 0% | 0% | 100% |
| Only the official dollar, 0.35 | twice | 24–25% | 43–44% | 0% | 1% | 89% |
| Only the official dollar, 0.35 | three times | 12–13% | 26–27% | 0% | 1–2% | 60–64% |
| Only the street dollar, 0.35 | same as calm | 53–73% | 25–40% | 0% | 0% | 100% |
| Only the street dollar, 0.35 | twice | 20–29% | 36–40% | 0% | 1–2% | 80–88% |
| Only the street dollar, 0.35 | three times | 11–15% | 19–21% | 0% | 1–2% | 53–60% |

| True state | Crisis noise | Both matter | Any clear winner | Leans street | Leans official | Cannot separate | Undecided |
|---|---|---|---|---|---|---|---|
| Both equal, 0.35 together | same as calm | 29–36% | 2% | 13–22% | 18–22% | 7–10% | 19–24% |
| Both equal, 0.35 together | twice | 2% | 3–4% | 13–16% | 15–21% | 45–50% | 13–16% |
| Both equal, 0.35 together | three times | 0–1% | 3–4% | 7–10% | 8–12% | 67–70% | 7–10% |
| Both equal, 0.5 together | same as calm | 71–79% | 0–1% | 4–9% | 4–6% | 0–1% | 10–14% |
| Both equal, 0.5 together | twice | 10–14% | 3–4% | 16–25% | 21–26% | 19–24% | 18–21% |
| Both equal, 0.5 together | three times | 1–2% | 3–4% | 13–16% | 15–18% | 48–52% | 12–15% |
| Both equal, 0.7 together | same as calm | 96–99% | 0% | 0–1% | 0% | 0% | 1–3% |
| Both equal, 0.7 together | twice | 36–44% | 2–4% | 12–22% | 15–19% | 4–6% | 18–21% |
| Both equal, 0.7 together | three times | 8–11% | 3–4% | 18–23% | 20–25% | 23–28% | 16–20% |
| Neither dollar matters | same as calm | 0% | 1% | 0% | 0–1% | 96% | 2% |
| Neither dollar matters | twice | 0% | 2% | 0–1% | 1% | 94–95% | 2% |
| Neither dollar matters | three times | 0% | 2% | 0–1% | 1% | 94% | 2% |

At twice the noise, the average range was ±0.27 for the official effect, ±0.28 for the street effect and ±0.22 for the combined effect.

## The warning signs

- The "fragile" tag marked 0–3% of verdicts that named a dollar when only one mattered, and 4–32% when both mattered equally.
- The test of whether prices move first gave a false alarm in at most 3.9% of runs.

Two percentages show the lowest and highest result in that row: either version of the gold rate as the true street rate, and prices that follow the dollars quickly or slowly.
