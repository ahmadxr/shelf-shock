import numpy as np
import pandas as pd

from shelfshock import items


def fix(**kwargs):
    return pd.DataFrame([{"series": "*", "value": None, **kwargs}])


def prices():
    index = pd.period_range("2012-12", "2014-02", freq="M")
    return pd.DataFrame({"a": np.arange(1.0, 16), "b": np.arange(101.0, 116)}, index=index)


def test_swap_changes_only_the_two_months():
    before = prices()
    after = items.correct(before, fix(month="2013-01", action="swap_with", value="2014-01"), {})
    changed = after.index[(after != before).any(axis=1)]
    assert [str(m) for m in changed] == ["2013-01", "2014-01"]
    assert after.loc["2013-01", "a"].item() == before.loc["2014-01", "a"].item()
    assert after.loc["2014-01", "b"].item() == before.loc["2013-01", "b"].item()


def test_repeated_month_uses_fao_then_missing_and_keeps_real_changes():
    p = prices().assign(c=1.0)
    month = pd.Period("2013-06", "M")
    p.loc[month, "b"] = p.loc[month - 1, "b"]
    fao = {"c": pd.Series({month: 1.5})}
    after = items.correct(p, fix(month="2013-06", action="repeated_month"), fao)
    assert after.loc[month, "a"] == p.loc[month, "a"]
    assert np.isnan(after.loc[month, "b"])
    assert after.loc[month, "c"] == 1.5


def test_missing_month_removes_two_monthly_changes():
    after = items.correct(prices(), fix(month="2013-06", action="set_missing"), {})
    lost = np.log(after["a"]).diff().isna().sum() - np.log(prices()["a"]).diff().isna().sum()
    assert lost == 2
