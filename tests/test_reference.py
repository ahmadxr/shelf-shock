"""The hand-collected files: fuel prices and import shares."""

import pandas as pd
import pytest

from shelfshock import import_shares, sources


def test_diesel_prices_form_one_unbroken_chain():
    fuel = sources.reference("fuel")
    assert len(fuel) == 14
    assert pd.to_datetime(fuel["date"]).is_monotonic_increasing
    assert (fuel["diesel_before"].iloc[1:].values == fuel["diesel_after"].iloc[:-1].values).all()
    assert (fuel["diesel_after"] > fuel["diesel_before"]).all()


def test_fao_supply_is_complete():
    supply = sources.reference("fao_supply")
    assert not supply.duplicated(["product", "element", "year"]).any()
    imports = supply[supply["element"] == "imports"].groupby("product")["year"].count()
    assert (imports.drop(["Cottonseed", "Cottonseed Oil"]) == 11).all()


def test_wheat_agrees_with_capmas_self_sufficiency_in_2024():
    wheat = sources.reference("fao_supply").query("product == 'Wheat and products' and year == 2024")
    t = wheat.set_index("element")["thousand_tonnes"]
    ratio = 100 * t["production"] / (t["production"] + t["imports"] - t["exports"])
    assert ratio == pytest.approx(44.3, abs=1)


def test_groups_match_the_shares():
    table = import_shares.by_item().set_index("item")
    assert table["share"].notna().all()
    # Frozen beef is an imported product; the FAO figure covers all beef.
    imported = table.query("exposure == 'imported'").drop("frozen_beef")
    assert (imported["share"] > 50).all()
    assert (table.query("exposure == 'local'")["share"] < 10).all()
