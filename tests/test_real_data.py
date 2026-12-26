"""Checks on the downloaded files. Skipped when data/raw/ is empty."""

import pandas as pd
import pytest

from shelfshock import cpi_chain, download, items, m0
from shelfshock.paths import RAW

pytestmark = pytest.mark.skipif(not (RAW / "capmas").exists(), reason="no downloaded data")


def test_files_match_the_manifest():
    assert download.verify() == []


def test_february_2024_matches_the_published_levels():
    index = cpi_chain.food_index()["total"]
    assert index[pd.Period("2024-01", "M")] == pytest.approx(242.8, abs=0.5)
    assert index[pd.Period("2024-02", "M")] == pytest.approx(281.4, abs=0.5)


def test_rebuilt_index_meets_the_annual_mark():
    _, annual = cpi_chain.corrected_rates()
    gaps = m0.index_gaps(cpi_chain.food_index(), annual)
    assert (gaps["largest_gap"] <= m0.ANNUAL_MARK).all()


def test_item_corrections_touch_only_listed_months():
    before, after = items.published(), items.build()
    changed = after.index[(after.ne(before) & ~(after.isna() & before.isna())).any(axis=1)]
    assert [str(m) for m in changed] == [
        "2013-01", "2014-01", "2023-10", "2025-01", "2025-05", "2025-08", "2026-06",
    ]
