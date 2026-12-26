"""How much of each item's supply Egypt imports, from FAO food balances.

Run:  uv run python -m shelfshock.import_shares
"""

from __future__ import annotations

import pandas as pd

from shelfshock import sources


def shares() -> pd.DataFrame:
    """Imports as a percent of production plus imports, by product and year.

    Exports are left out of the sum on purpose. Egypt re-exports beans and lentils,
    and subtracting exports pushes their import share above 100%.
    """
    supply = sources.reference("fao_supply").pivot_table(
        index=["product", "year"], columns="element", values="thousand_tonnes"
    )
    supply = supply[["production", "imports"]].fillna(0)
    total = supply.groupby("product").sum()
    by_year = 100 * supply["imports"] / supply.sum(axis=1)
    return pd.DataFrame(
        {
            "share": 100 * total["imports"] / total.sum(axis=1),
            "lowest_year": by_year.groupby("product").min(),
            "highest_year": by_year.groupby("product").max(),
        }
    )


def by_item() -> pd.DataFrame:
    """One row for each item and the product behind it. Chicken has two: its feeds."""
    names = sources.reference("item_map")[["item", "exposure", "fao_product"]]
    names = names.assign(fao_product=names["fao_product"].str.split(" + ", regex=False))
    return names.explode("fao_product").join(shares(), on="fao_product")


if __name__ == "__main__":
    print(by_item().round(0).to_string(index=False))
