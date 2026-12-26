import numpy as np
import pandas as pd
import pytest

from shelfshock import cpi_chain


def months(first, last):
    return pd.period_range(first, last, freq="M")


@pytest.fixture
def true_level():
    index = months("2013-01", "2016-12")
    rng = np.random.default_rng(1)
    return pd.DataFrame({"total": np.exp(np.cumsum(rng.normal(0.01, 0.02, len(index))))}, index=index)


def test_chain_recovers_a_known_index(true_level):
    monthly = 100 * (true_level / true_level.shift(1) - 1)
    annual = 100 * (true_level / true_level.shift(12) - 1)
    monthly.loc["2014-01":"2014-12"] = np.nan  # as in CAPMAS's tables
    built = cpi_chain.chain(monthly.loc["2014-01":], annual.loc["2015-01":])
    expected = true_level.loc["2014-01":] / true_level.loc[pd.Period("2014-12", "M")]
    pd.testing.assert_frame_equal(built, expected, check_freq=False)


def test_a_missing_rate_leaves_a_gap_and_is_not_filled(true_level):
    monthly = 100 * (true_level / true_level.shift(1) - 1)
    annual = 100 * (true_level / true_level.shift(12) - 1)
    monthly.loc[pd.Period("2016-05", "M")] = np.nan
    built = cpi_chain.chain(monthly.loc["2015-01":], annual.loc["2015-01":])
    assert built.loc["2016-04"].notna().all().all()
    assert built.loc["2016-05":].isna().all().all()
