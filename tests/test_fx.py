import numpy as np
import pandas as pd
import pytest

from shelfshock import fx, gold_check, sources


def test_gold_formula_on_30_january_2024():
    assert fx.gold_implied_rate(4000, 2043.05) == pytest.approx(69.6, abs=0.05)


def test_formula_returns_the_rate_it_was_built_from():
    world, rate = 1800.0, 31.0
    local = world / sources.TROY_OUNCE_GRAMS * sources.PURITY_21K * rate
    assert fx.gold_implied_rate(local, world) == pytest.approx(rate)


def test_london_closed_days_use_the_last_price():
    days = pd.date_range("2024-01-05", "2024-01-07")
    street = gold_check.daily_street(pd.Series(3000.0, days), pd.Series([2050.0], days[:1]))
    assert street.nunique() == 1 and street.notna().all()


def test_long_gaps_in_the_london_price_are_not_filled():
    days = pd.date_range("2024-01-01", periods=10)
    street = gold_check.daily_street(pd.Series(3000.0, days), pd.Series([2050.0], days[:1]))
    assert np.isnan(street.iloc[-1])


def test_press_quotes_are_well_formed():
    quotes = sources.reference("press_quotes")
    assert (quotes["low"] <= quotes["high"]).all()
    assert set(quotes["use"]) == {"main", "vague_date", "repeated_text"}
    assert quotes.loc[quotes["use"] != "main", "note"].notna().all()
    assert quotes["url"].str.startswith("http").all()
    assert not quotes.duplicated(["date", "url"]).any()
