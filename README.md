# Shelf Shock: which dollar do Egypt's food prices follow?

A US dollar in Egypt often has two prices: the official one at the bank, and the one people pay on the street. When they drift apart, which should a food company watch?

**Short answer: do not price food by the official dollar alone.** From March 2023 to February 2024 the official dollar stood still while food went up 41% and the street dollar 67%. Then the pound was floated, the official dollar jumped, and food hardly moved.

![Verdict: do not price food in Egypt by the official dollar alone. Five findings, each with bars for the official dollar, the street dollar and food. The numbers are in the table below.](docs/charts/5_verdict.png)

The chart shows what moved together. It doesn't prove that the street dollar caused the rise.

Short on time? Read the [one-page summary for a pricing manager](docs/memo/memo.pdf).

## What the data shows

| | Period | Official dollar | Street dollar | Food |
|---|---|---|---|---|
| 1. The dollar more than tripled. Food rose a lot too, but less | Feb 2022 to Feb 2025 | +222% | +220% | **+150%** |
| 2. Food kept rising while the official dollar was frozen | Mar 2023 to Feb 2024 | 0% | +67% | **+41%** |
| 3. When the official dollar jumped, food hardly moved | Feb to Dec 2024 | +64% | −17% | **+2%** |
| 4. But the street dollar can mislead too | Feb to Oct 2016 | +13% | +80% | **+15%** |

Some foods rose far more than others. By February 2025, meat, bread and dairy cost about 2.8 times what they did in February 2022. Vegetables, sugar and oils cost less than twice as much.

It isn't only about imports. In the year to February 2024, potatoes and tomatoes, which are grown in Egypt, went up about as much on average as the imported items. That's a weak test, though, with only two local items.

So if you set food prices, watch both dollars. When they split, the official rate alone can hide a price rise.

## What could food cost in 2027 and 2028?

If the dollar goes where experts expect it, food would go up about 7% in 2027 and 7% again in 2028.

![Forecast: food that costs 100 pounds now would cost 107 in December 2027 and 115 in December 2028. The range without a crash of the pound is 102 to 126 in December 2028. If the dollar stays at 55 pounds the rise is 13% over both years, and if the pound crashes and a dollar costs 75, it is 35%.](docs/charts/6_forecast.png)

The dollar's path is the middle of six forecasts: IMF, S&P, a Reuters poll, Goldman Sachs, Capital Economics and BNP Paribas. The light blue range only holds if the pound doesn't crash. In about 3 of 10 past 12-month periods the dollar jumped by 15% or more, and forecasters didn't see it coming.

### How good is the model?

I went back to past years, made the forecast again with only the data from one year before, and compared it with what really happened.

![Accuracy test, forecast and real rise of food prices for each year. 2019: 7% and -3%. 2020: 11% and 1%. 2021: 15% and 13%. 2022, the pound crashed: 8% and 32%. 2023, the pound crashed: 5% and 62%. 2024: 17% and 23%. 2025: 13% and 3%. 2026: 12% and 9%.](docs/charts/7_backtest.png)

It's a rough guide in calm times. The forecast is about 9 points off and mostly too high, so when it says 12%, the real rise is usually somewhere between -1% and 18%. Guessing "no change" was even a little closer, at 7 points. When the pound crashes, don't trust it: it was 37 points off.

At least half of the miss comes from not knowing the dollar. With the real dollar price, the same model was 4 points off in calm times and 18 in a crash. So use it for "what if the dollar goes to this price?" rather than as a promise.

The full numbers are in the [forecast](docs/forecast.md) and the [accuracy test](docs/backtest.md).

## What if the dollar goes up?

If the dollar goes up 20%, food would cost about 11% more six months later. The range is wide, 6% to 18%, because Egypt had only a few devaluations to learn from.

![Dashboard page: if the dollar goes up 20%, from 54 to 65 pounds, food that costs 100 pounds today would cost about 111 pounds six months later, or anything from 106 to 118. For every 100 pounds, meat would cost 13 pounds more, bread, dairy and vegetables 11 more, sugar and oils 9 more.](docs/dashboard/2_what_if.jpg)

You can try your own number in two ways:

- **Excel:** download [`what_if.xlsx`](excel/what_if.xlsx) and change the yellow cells.
- **Power BI:** open [`powerbi/shelf_shock.pbip`](powerbi) in Power BI Desktop and click "Refresh now" once. It needs the whole `powerbi` folder, but no database.

You can also let only one of the two dollars go up. With the official dollar alone, the tool gives no number for any food, because the data can't tell how much it does by itself. The rules and all the answers are in the [notes on the tool](docs/what_if.md).

### Which dollar does the model pick?

It leans towards the street dollar, but the official one may matter just as much. If I leave out February 2024, the street dollar's lead shrinks from about 0.3 to about 0.1. The effect of both dollars together is much firmer: it stays in every check. The [model results](docs/model_results.md) have all the numbers.

## The charts behind it

Click a chart to see it full size.

<table>
  <tr>
    <td width="50%" valign="top">
      <b>What did food do while the official dollar stood still?</b><br>
      <a href="docs/charts/1_which_dollar.png"><img src="docs/charts/1_which_dollar.png" alt="Official dollar, street dollar and food prices from January 2023 to December 2024" width="100%"></a>
    </td>
    <td width="50%" valign="top">
      <b>How did food move after each devaluation since 2016?</b><br>
      <a href="docs/charts/2_five_devaluations.png"><img src="docs/charts/2_five_devaluations.png" alt="Food and both dollars around each of the five devaluations" width="100%"></a>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <b>How much did each food go up, and when?</b><br>
      <a href="docs/charts/3_food_groups.png"><img src="docs/charts/3_food_groups.png" alt="Six cards, one for each food group, from February 2022 to February 2025" width="100%"></a>
    </td>
    <td width="50%" valign="top">
      <b>Did imported food move differently?</b><br>
      <a href="docs/charts/4_imported_and_local.png"><img src="docs/charts/4_imported_and_local.png" alt="Price changes of 14 items, grouped from mostly imported to local" width="100%"></a>
    </td>
  </tr>
</table>

## Limits

- World prices, harvests, Ramadan and fuel move food prices too. Part of the 2023 rise may also be a late reaction to the official devaluations of October 2022 and January 2023.
- The street dollar is an estimate. I found no public monthly series, so I worked it out from the price of gold in Egypt. I checked it against press quotes on 53 days, and the median gap is 2.8%. In April 2023 it was about 20% too high.
- The 41% rise from March 2023 to February 2024 was uneven. Food was up 22% by January, and the rest came in February alone.
- Most of the evidence comes from one crisis, 2022 to 2024. The 2016 episode points the other way.
- All the food prices come from Egypt's statistics agency. I found no independent price data to check them against.
- The food index covers the whole country, but the prices of single items cover cities only.
- The forecast assumes a smooth rise of the dollar. Egypt's dollar has mostly stood still and then jumped, and no model here can say when.

There are longer notes on [the charts](docs/charts/README.md) and [the data tests](docs/m0_results.md).

## How it works

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 18, "rankSpacing": 36}}}%%
flowchart TB
    subgraph download ["1. Download"]
        capmas["<b>CAPMAS</b><br>food prices"]
        gramaty["<b>Gramaty</b><br>gold in Egypt"]
        worldbank["<b>World Bank</b><br>world prices,<br>official dollar"]
        imf["<b>IMF</b><br>official dollar"]
        fao["<b>FAO</b><br>fills gaps<br>in prices"]
    end
    subgraph clean ["2. Clean in PostgreSQL"]
        direction LR
        raw["<b>raw</b><br>as received,<br>nothing corrected"]
        staging["<b>staging</b><br>10 listed fixes,<br>with reasons"]
        marts["<b>marts</b><br>monthly prices,<br>food index,<br>both dollars"]
        raw --> staging --> marts
    end
    checks{"<b>3. Six checks</b><br>Does the data<br>look right?"}
    pass["<b>New tables saved</b><br>charts are drawn"]
    fail["<b>Load stops</b><br>old tables stay"]
    download --> clean --> checks
    checks -- yes --> pass
    checks -- no --> fail
    style pass stroke:#2e9e4f,stroke-width:3px
    style fail stroke:#d64545,stroke-width:3px
```

There are 228 files, and [`data/manifest.csv`](data/manifest.csv) lists each one with its address, date and fingerprint. The [SQL](sql) and the [six checks](sql/checks) are plain files you can read. WFP's food prices and the IMF's food index only check the results, so the database doesn't load them. The yearly inflation goes straight to the forecast and the accuracy test.

The official tables contain mistakes. Two months of item prices were swapped, two minus signs were lost, and three months repeat the month before. I list every fix with its reason in [`corrections.csv`](data/reference/corrections.csv) and never change the raw files.

Two short notes explain [why I chose this price source](docs/adr/0001-price-source.md) and [why I used gold for the street dollar](docs/adr/0002-street-dollar.md).

## Run it yourself

You need [uv](https://docs.astral.sh/uv/) and PostgreSQL 18, with its command-line tools on your path. If you don't have Python 3.12, uv installs it.

1. Create a login and an empty database. The first command asks for a new password for `shelfshock`, and either may ask for your PostgreSQL admin password.

   ```
   createuser -U postgres --pwprompt shelfshock
   createdb -U postgres --owner shelfshock shelfshock
   ```

2. Copy `.env.example` to `.env` and put the `shelfshock` password in it.

3. Download the data, build the database, draw the charts, run the model and write the what-if files.

   ```
   uv run python -m shelfshock.run --all
   uv run python -m shelfshock.charts
   uv run python -m shelfshock.score
   uv run python -m shelfshock.forecast
   uv run python -m shelfshock.backtest
   uv run python -m shelfshock.export
   ```

4. Run the tests.

   ```
   uv run pytest
   ```

The load deletes and rebuilds its tables, so it only accepts a database whose name starts with `shelfshock`.

The tests run on made-up data with the official tables' errors planted in it, then again on the real files once you've downloaded them. Without a database, the tests that need one are skipped.

Your results may differ if a source has revised its data since I downloaded it. The download prints the names of the files that changed. The two IMF files always change, because they contain the time of the request.

## Data and credits

| Data | Source | Terms |
|---|---|---|
| Food price index and item prices | [CAPMAS](https://www.capmas.gov.eg/data/mainSubject/1/subSubject/13), Egypt's statistics agency | Credit required, no sale of the data |
| Official exchange rate | [IMF](https://data.imf.org/) and [World Bank](https://datacatalog.worldbank.org/search/dataset/0037798/global-economic-monitor) | IMF: credit required, commercial reuse needs permission. World Bank: CC BY 4.0 |
| Gold price in Egypt | [Gramaty](https://github.com/gramatyapp/egypt-gold-price-api) | CC BY 4.0 |
| Egypt's yearly inflation, used to estimate the later dollar | [World Bank](https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG?locations=EG) | CC BY 4.0 |
| World gold price | [World Bank commodity prices](https://www.worldbank.org/en/research/commodity-markets) | World Bank: CC BY 4.0. The prices behind it come from the London gold market, which has its own terms |
| Gaps in item prices, import shares | [FAO](https://fpma.fao.org/giews/fpmat4/global/) and [FAOSTAT](https://www.fao.org/faostat/) | CC BY 4.0 and FAO's database terms |
| Checks only: food index (IMF) and food prices (WFP) | [IMF](https://data.imf.org/) and [WFP](https://data.humdata.org/dataset/wfp-food-prices-for-egypt) | IMF as above. WFP: CC BY-IGO |
| Street dollar quotes | Egyptian and international press, [each with its link](data/reference/press_quotes.csv) | Facts quoted with a link |

I rebuilt the food index from the published monthly and yearly changes, and calculated the street dollar myself. Neither is an official figure, and none of these organisations has reviewed this project.

The downloaded tables aren't in this repository, because CAPMAS doesn't say whether they may be republished. The code gets them from the source.

## Licence

The code is under the [MIT licence](LICENSE). The data keeps its sources' terms, listed above.
