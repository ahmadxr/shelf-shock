# 0002. Measure the street dollar with gold

Date: 26 December 2026. Status: accepted.

## Decision

The street dollar is worked out from gold. We divide the Egyptian price of a gram of 21-karat gold by the world price of the same gold in dollars. Every main result that uses it is run twice: with gold alone, and with gold corrected by press quotes, at least for April 2023.

## Why

The official rate was nearly flat for months while people paid far more on the street. The project's question cannot be answered without the second price, and no official series of it exists.

Gold is priced in dollars worldwide and sold openly in Egypt every day. Its local price therefore shows which exchange rate people really use.

| Option | Why it was turned down |
|---|---|
| Official rate alone | It misses the street quotes by a median of 27%. It is kept as the other side of the comparison. |
| Press quotes alone | They cover only 19 separate months in 2013 to 2024, and most come from one outlet. They are kept as the check and the correction. |

Gold gives a value for all 152 months of the study. Against press quotes on 53 days its median gap is 2.8%, and 81% of days are within 10%. In calm years, such as 2017 to 2021, it stays within about 1% of the official rate on a yearly average, as it should.

## What we accept

- **April 2023 is wrong.** Gold ran 20% above the street dollar on average that month, and up to 34%. The gold price itself is confirmed by a second site. The likely reason is a rush into gold, which this method reads as a weaker pound.
- **It also runs high** by about 7% to 9% in December 2022 and in March, May and June 2023. So the method errs in one direction during the most important crisis.
- **March to November 2022 is unchecked.** No press quote was found for those months.
- **Some gold prices before March 2016 are estimates** made by the source. The model is also run from 2016 to test this.
- **The gold source is small and has no named owner.** Its files are saved, and press quotes are the outside check.

Results may say that prices moved with the street dollar as measured by gold. They may not call it the exact street rate.

## What would change this

- The two versions of a main result disagree on which dollar wins. Then the result is reported as undecided.
- A documented daily street rate for 2022 to 2024 becomes available.
