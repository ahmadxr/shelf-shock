"""CAPMAS's known faults are planted in made-up files. The pipeline must undo them."""

import made_up_data
import pandas as pd
import pytest

from shelfshock import cpi_chain, download, fx, items, sources


@pytest.fixture(scope="module")
def truth(tmp_path_factory):
    folder = tmp_path_factory.mktemp("made_up")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sources, "RAW", folder / "raw")
        patch.setattr(download, "RAW", folder / "raw")
        patch.setattr(download, "MANIFEST", folder / "manifest.csv")
        yield made_up_data.write(folder)


def same(found, true):
    pd.testing.assert_frame_equal(found, true[found.columns], check_names=False, check_freq=False)


def test_the_food_index_is_rebuilt_from_faulty_rates(truth):
    same(cpi_chain.food_index(), truth.index["2014-01":])


def test_item_prices_are_corrected_and_only_unknown_ones_are_missing(truth):
    found = items.build()
    same(found, truth.items.where(found.notna()))

    listed = sources.reference("check_exceptions").query("check_name == 'gaps'")
    expected = set(zip(listed["series"], listed["month"], strict=True))
    expected |= {("flour", "2023-10"), ("lentils", "2026-06")}
    no_backup = sources.reference("item_map").query("fao_series.isna()")["item"]
    expected |= {(i, m) for i in no_backup for m in ("2025-01", "2025-05", "2025-08")}
    expected -= {("tea", "2025-08")}  # tea did change that month
    missing = found.isna().stack()
    assert {(item, str(m)) for (m, item), gone in missing.items() if gone} == expected


def test_both_dollars_are_recovered(truth):
    official = fx.official_monthly()
    pd.testing.assert_series_equal(
        official, truth.official[: official.index[-1]], check_names=False, check_freq=False
    )
    pd.testing.assert_series_equal(fx.street_monthly(), truth.street, check_names=False, check_freq=False)


def test_verify_finds_a_changed_and_a_missing_file(truth):
    assert download.verify() == []
    changed, missing = (download.RAW / "fao" / f"{name}.json" for name in ("sugar", "flour"))
    held = changed.read_bytes(), missing.read_bytes()
    changed.write_text("{}")
    missing.unlink()
    assert sorted(download.verify()) == ["fao/flour.json", "fao/sugar.json"]
    changed.write_bytes(held[0])
    missing.write_bytes(held[1])


def test_pull_replaces_only_missing_and_damaged_files(tmp_path, monkeypatch):
    monkeypatch.setattr(download, "RAW", tmp_path / "raw")
    monkeypatch.setattr(download, "MANIFEST", tmp_path / "manifest.csv")
    monkeypatch.setattr(
        download, "sources", lambda: [download.Source(n, f"http://{n}", "test") for n in ("a", "b", "c")]
    )
    pulled = []

    def fetch(source):
        pulled.append(source.path)
        return source.path.encode()

    monkeypatch.setattr(download, "fetch", fetch)
    download.pull()
    assert sorted(pulled) == ["a", "b", "c"]

    pulled.clear()
    (tmp_path / "raw" / "a").write_bytes(b"half a fi")  # an interrupted download
    (tmp_path / "raw" / "b").unlink()
    download.pull()
    assert sorted(pulled) == ["a", "b"]
    assert download.verify() == []
