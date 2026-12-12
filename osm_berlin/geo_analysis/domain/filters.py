
"""Category filtering logic for BerlinBot."""


def _split_values(series):
    """Split semicolon-separated category values."""
    return (
        series.fillna("")
        .astype(str)
        .str.split(";")
        .apply(lambda v: [x.strip() for x in v if x.strip()])
    )


def filter_category(gdf, col, category):
    """Filter objects by a selected category."""

    if category == "All":
        return gdf

    if col not in gdf.columns:
        return gdf.iloc[0:0].copy()

    mask = _split_values(gdf[col]).apply(
        lambda values: category in values
    )

    return gdf.loc[mask].copy()
