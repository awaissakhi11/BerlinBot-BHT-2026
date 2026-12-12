
import pandas as pd
from osm_berlin.geo_analysis.domain.filters import filter_category


def test_filter_category_finds_matching_rows():
    df = pd.DataFrame({
        "name": ["A", "B"],
        "cuisine": ["italian;pizza", "greek"]
    })

    result = filter_category(df, "cuisine", "pizza")

    assert list(result["name"]) == ["A"]
  
