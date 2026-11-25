import os
import json

import numpy                         as np
import pandas                        as pd
import geopandas                     as gpd
import folium
from folium.plugins                  import HeatMap, MarkerCluster
from branca.colormap                 import LinearColormap
import streamlit                     as st
from streamlit_folium                import st_folium

import core.HelperTools              as ht
import core.chat                     as chat
from config                          import pdict as CFG      # only for CRS and thresholds


# =============================================================================
# 1) Loading
# =============================================================================
@st.cache_data
def load_areas(file, key):
    """Load Berlin postal-code or district polygons."""

    # Step 1: Read the CSV file
    path = os.path.join("datasets", file)
    df = pd.read_csv(path, sep=";", dtype={key: str})

    # Step 2: Convert WKT text into geometry
    geometry = gpd.GeoSeries.from_wkt(
        df["geometry"],
        crs=CFG["crs_geo"]
    )

    # Step 3: Create GeoDataFrame
    gdf = gpd.GeoDataFrame(
        df[[key]].copy(),
        geometry=geometry,
        crs=CFG["crs_geo"]
    )

    # Step 4: Remove missing area identifiers
    gdf = gdf.dropna(subset=[key])

    # Step 5: Combine duplicate area polygons
    gdf = gdf.dissolve(by=key, as_index=False)

    return gdf[[key, "geometry"]]


@st.cache_data
def load_osm_points(file):
    """Load OSM locations as geographic points."""

    # Read CSV and preserve postcodes as text
    path = os.path.join("datasets", file)

    df = pd.read_csv(
        path,
        sep=";",
        dtype={"addr:postcode": str}
    )

    # Remove records without valid coordinates
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    df = df.dropna(subset=["lat", "lon"])

    # Create location points (longitude first!)
    geometry = gpd.points_from_xy(
        df["lon"],
        df["lat"]
    )

    gdf = gpd.GeoDataFrame(
        df,
        geometry=geometry,
        crs=CFG["crs_geo"]
    )

    return gdf


@ht.timer
def preprop_resid(dfr):
    """Prepare Berlin population data by postal code."""

    d = dfr[["plz", "einwohner"]].copy()

    d = d.rename(columns={
        "plz": "PLZ",
        "einwohner": "Einwohner"
    })

    # Keep postal codes as five-digit strings
    d["PLZ"] = d["PLZ"].astype(str).str.zfill(5)

    # Convert population to numeric values
    d["Einwohner"] = pd.to_numeric(
        d["Einwohner"],
        errors="coerce"
    )

    # Keep only Berlin postal codes
    d = d[
        (d["PLZ"] >= "10000") &
        (d["PLZ"] < "14200")
    ]

    return d.reset_index(drop=True)

# =============================================================================
# 2) Spatial join and category filter
# =============================================================================
def assign_area(gdf_points, gdf_areas, key):
    """Assign each point to a postal code or district."""

    # Make sure both datasets use the same CRS
    areas = gdf_areas.to_crs(gdf_points.crs)

    # Spatial join: find polygons containing each point
    joined = gpd.sjoin(
        gdf_points,
        areas[[key, "geometry"]],
        how="left",
        predicate="within"
    )

    # Keep one result per original point
    joined = joined.loc[
        ~joined.index.duplicated(keep="first")
    ]

    # Remove GeoPandas helper column
    joined = joined.drop(
        columns=["index_right"],
        errors="ignore"
    )

    return joined


def _split_values(series):
    """'italian;pizza' -> ['italian', 'pizza'] (empty list if missing)"""
    return series.fillna("").astype(str).str.split(";").apply(lambda v: [x.strip() for x in v if x.strip()])


def category_options(gdf, col, n=10):
    """Return the most common category values."""

    if col not in gdf.columns:
        return []

    values = _split_values(gdf[col]).explode()
    values = values.dropna()
    values = values[values != ""]

    return values.value_counts().head(n).index.tolist()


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

# =============================================================================
# 3) Indicators
# =============================================================================
def residents_by_area(df_res, gdf_plz, gdf_dis, key):
    """Return resident counts for each postal code or district."""

    # Make sure postal codes use the same data type
    df_res = df_res.copy()
    df_res["PLZ"] = df_res["PLZ"].astype(str)

    if key == "PLZ":
        result = gdf_plz[["PLZ"]].merge(
            df_res[["PLZ", "Einwohner"]],
            on="PLZ",
            how="left"
        )
        return result

    # Calculate postal-code centres in metres
    centres = gdf_plz.to_crs(CFG["crs_metric"]).copy()
    centres["geometry"] = centres.geometry.centroid

    # Convert districts to the same projected CRS
    districts = gdf_dis.to_crs(CFG["crs_metric"])

    # Find the nearest district for each PLZ centre
    joined = gpd.sjoin_nearest(
        centres[["PLZ", "geometry"]],
        districts[["Bezirk", "geometry"]],
        how="left"
    )

    joined = joined.loc[
        ~joined.index.duplicated(keep="first")
    ]

    # Attach population data
    joined = joined.merge(
        df_res[["PLZ", "Einwohner"]],
        on="PLZ",
        how="left"
    )

    # Sum the residents for each district
    result = joined.groupby(
        "Bezirk", as_index=False
    )["Einwohner"].sum(min_count=1)

    return result


def aggregate(gdf_points, gdf_areas, key, indicator, residents):
    """Calculate counts and density indicators for each area."""

    # 1. Count objects assigned to each area
    counts = (
        gdf_points.groupby(key)
        .size()
        .reset_index(name="count")
    )

    # 2. Start from all polygons, including empty areas
    result = gdf_areas.merge(counts, on=key, how="left")
    result["count"] = result["count"].fillna(0).astype(int)

    # 3. Calculate area in square kilometres
    result["area_km2"] = (
        result.to_crs(CFG["crs_metric"]).geometry.area / 1_000_000
    )

    # 4. Add population
    result = result.merge(
        residents[[key, "Einwohner"]],
        on=key,
        how="left"
    )

    # 5. Calculate the selected indicator
    if indicator == "Number":
        result["value"] = result["count"]

    elif indicator == "Number per km2":
        result["value"] = (
            result["count"] / result["area_km2"].replace(0, np.nan)
        )

    elif indicator == "Number per 10,000 residents":
        result["value"] = (
            result["count"] / result["Einwohner"].replace(0, np.nan)
        ) * 10000

        # Avoid misleading rates for very small populations
        result.loc[
            result["Einwohner"].isna()
            | (result["Einwohner"] < CFG["min_residents"]),
            "value"
        ] = np.nan

    else:
        raise ValueError("Unknown indicator: " + str(indicator))

    return result


# =============================================================================
# 4) Data quality
# =============================================================================

def quality_report(gdf_points, gdf_areas, subcat=None):
    """Check the quality of downloaded OpenStreetMap data."""

    points = gdf_points.copy()
    total = len(points)
    results = []

    def add(check, value):
        results.append({"Check": check, "Result": value})

    # 1. Total objects
    add("Total objects", total)

    # 2. Missing names
    missing_names = (
        points["name"].isna()
        | (points["name"].fillna("").astype(str).str.strip() == "")
    )
    add("Without name (%)", round(missing_names.mean() * 100, 2) if total else 0)

    # 3. Missing category information
    if subcat and subcat in points.columns:
        missing_cat = (
            points[subcat].isna()
            | (points[subcat].fillna("").astype(str).str.strip() == "")
        )
        add("Without category (%)", round(missing_cat.mean() * 100, 2) if total else 0)

    # 4. Points without a matching postal code
    add("Outside PLZ areas", int(points["PLZ"].isna().sum()))

    # 5. Check plausible Berlin coordinates
    lat_min, lat_max = CFG["berlin_lat"]
    lon_min, lon_max = CFG["berlin_lon"]

    invalid = (
        ~points["lat"].between(lat_min, lat_max)
        | ~points["lon"].between(lon_min, lon_max)
    )
    add("Implausible coordinates", int(invalid.sum()))

    # 6. Check postcode consistency
    postcode = points["addr:postcode"].astype("string").str.strip()
    assigned = points["PLZ"].astype("string").str.strip()

    has_postcode = postcode.notna() & (postcode != "")
    comparable = has_postcode & assigned.notna()

    add("Objects with postcode (%)",
        round(has_postcode.mean() * 100, 2) if total else 0)

    if comparable.any():
        matches = (postcode[comparable] == assigned[comparable])
        add("Postcode agreement (%)", round(matches.mean() * 100, 2))
    else:
        add("Postcode agreement (%)", np.nan)

    # 7. Postal-code areas without objects
    counts = points.groupby("PLZ").size()
    empty_areas = ~gdf_areas["PLZ"].isin(counts.index)
    add("PLZ areas without objects", int(empty_areas.sum()))

    # 8. Near-duplicate locations with the same name
    named = points.loc[~missing_names].copy()
    duplicates = 0

    if len(named) > 1:
        named = named.to_crs(CFG["crs_metric"])
        named["_name"] = named["name"].astype(str).str.strip().str.lower()

        for _, group in named.groupby("_name"):
            if len(group) < 2:
                continue

            nearby = gpd.sjoin(
                group[["geometry"]],
                group[["geometry"]].copy().set_geometry(
                    group.geometry.buffer(CFG["dup_distance_m"])
                ),
                how="inner",
                predicate="within"
            )

            nearby = nearby[
                nearby.index != nearby["index_right"]
            ]

            duplicates += nearby.index.nunique()

    add("Near-duplicate objects", duplicates)

    return pd.DataFrame(results, columns=["Check", "Result"])



# =============================================================================
# 5) Map
# =============================================================================

def make_map(gdf_points, gdf_agg, maptype, key="PLZ",
             colors=("yellow", "red"), caption="Value"):
    """Create a Folium map with three display options."""

    # Create the base map of Berlin
    m = folium.Map(
    location=[52.52, 13.40],
    zoom_start=10,
    tiles=None)

    # --------------------------------------------------
    # 1. Choropleth map
    # --------------------------------------------------
    if maptype == "Choropleth":

        valid = gdf_agg["value"].dropna()

        vmin = float(valid.min()) if len(valid) else 0
        vmax = float(valid.max()) if len(valid) else 1

        if vmax <= vmin:
            vmax = vmin + 1

        colormap = LinearColormap(
            colors=colors,
            vmin=vmin,
            vmax=vmax,
            caption=caption
        )

        # Choose a colour for each area
        def style_function(feature):
            value = feature["properties"].get("value")

            if value is None or pd.isna(value):
                fill_color = "lightgrey"
            else:
                fill_color = colormap(value)

            return {
                "fillColor": fill_color,
                "color": "white",
                "weight": 1,
                "fillOpacity": 0.7
            }

        # Add postal-code or district polygons
        folium.GeoJson(
            gdf_agg.to_crs("EPSG:4326").to_json(),
            style_function=style_function,
            tooltip=folium.GeoJsonTooltip(
                fields=[key, "count", "value"],
                aliases=["Area:", "Locations:", "Indicator:"]
            )
        ).add_to(m)

        # Add the colour legend
        colormap.add_to(m)

    # --------------------------------------------------
    # 2. Heatmap
    # --------------------------------------------------
    elif maptype == "Heatmap":

        # Folium requires latitude before longitude
        coordinates = gdf_points[
            ["lat", "lon"]
        ].dropna().values.tolist()

        if coordinates:
            HeatMap(
                coordinates,
                radius=12,
                blur=15
            ).add_to(m)

    # --------------------------------------------------
    # 3. Point map with marker clusters
    # --------------------------------------------------
    else:

        marker_cluster = MarkerCluster().add_to(m)

        for _, row in gdf_points.iterrows():

            if pd.isna(row["lat"]) or pd.isna(row["lon"]):
                continue

            # Use a default name if missing
            name = row.get("name")

            if pd.isna(name) or str(name).strip() == "":
                name = "Unnamed location"

            folium.Marker(
                location=[row["lat"], row["lon"]],
                tooltip=str(name)
            ).add_to(marker_cluster)

    return m

# =============================================================================
# 6) Streamlit app
# =============================================================================
@st.cache_data(show_spinner="Loading data and assigning areas ...")
def prepare_source(label, pdict):
    """Loads one OSM source, assigns PLZ and Bezirk (spatial join) and runs the quality check"""
    cfg = pdict["sources"][label]
    plz = load_areas(pdict["file_plz"], "PLZ")
    dis = load_areas(pdict["file_dis"], "Bezirk")
    pts = load_osm_points(cfg["file"])
    pts = assign_area(pts, plz, "PLZ")
    pts = assign_area(pts, dis, "Bezirk")
    return pts, plz, dis, quality_report(pts, plz, cfg["subcat"])


def _download_date(pdict, label):
    path = "datasets/" + pdict["file_info"]
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f).get(label, "unknown")
    return "unknown"



@ht.timer
def make_streamlit_app(pdict, df_residents):
    """Interactive Berlin OpenStreetMap dashboard."""

    st.set_page_config(
        page_title="BerlinBot",
        layout="wide"
    )

    st.title("BerlinBot - Explore Berlin")
    st.write(
        "Explore restaurants, playgrounds, pharmacies "
        "and other places across Berlin."
    )

    # ---------------------------------------
    # 1. Select data source
    # ---------------------------------------
    src = st.sidebar.selectbox(
        "Data source",
        list(pdict["sources"].keys())
    )

    cfg = pdict["sources"][src]

    if not os.path.exists("datasets/" + cfg["file"]):
        st.error("Dataset not found. Run download_osm.py first.")
        return

    pts, plz, dis, quality = prepare_source(src, pdict)

    # ---------------------------------------
    # 2. Category filter
    # ---------------------------------------
    options = ["All"] + category_options(
        pts, cfg["subcat"]
    )

    cat = st.sidebar.selectbox(
        "Category",
        options,
        key="cat_" + src
    )

    pts_f = filter_category(
        pts, cfg["subcat"], cat
    )

    if pts_f.empty:
        st.warning("No locations found for this category.")
        return

    # ---------------------------------------
    # 3. Geographic area
    # ---------------------------------------
    area_label = st.sidebar.selectbox(
        "Area unit",
        list(pdict["areas"].keys())
    )

    key = pdict["areas"][area_label]

    if key == "PLZ":
        areas = plz
    else:
        areas = dis

    # ---------------------------------------
    # 4. Indicator and map type
    # ---------------------------------------
    ind = st.sidebar.selectbox(
        "Indicator",
        pdict["indicators"]
    )

    mtype = st.sidebar.selectbox(
        "Map type",
        pdict["maptypes"]
    )

    # Population for selected area
    residents = residents_by_area(
        df_residents, plz, dis, key
    )

    # Calculate geographic statistics
    agg = aggregate(
        pts_f, areas, key, ind, residents
    )

    # ---------------------------------------
    # 5. Summary statistics
    # ---------------------------------------
    total = len(pts_f)

    empty_areas = int(
        (agg["count"] == 0).sum()
    )

    valid = agg.dropna(subset=["value"])

    if not valid.empty:
        top_area = str(
            valid.loc[valid["value"].idxmax(), key]
        )
    else:
        top_area = "N/A"

    col1, col2, col3 = st.columns(3)

    col1.metric("Locations", total)
    col2.metric("Areas without locations", empty_areas)
    col3.metric("Highest indicator area", top_area)

    # ---------------------------------------
    # 6. Interactive map
    # ---------------------------------------
    st.subheader("Berlin Map")

    m = make_map(
        pts_f,
        agg,
        mtype,
        key=key,
        caption=ind
    )

    st_folium(
        m,
        width=1000,
        height=600,
        returned_objects=[]
    )

    st.caption(
        "Data: © OpenStreetMap contributors | "
        "Downloaded: " + _download_date(pdict, src)
    )

    # ---------------------------------------
    # 7. Statistics table
    # ---------------------------------------
    with st.expander("Top 3 areas and data table"):

        columns = [
            key, "count", "area_km2",
            "Einwohner", "value"
        ]

        table = agg[columns].copy()

        table = table.sort_values(
            "value",
            ascending=False,
            na_position="last"
        )

        st.write("Top 3 areas")
        st.dataframe(table.head(3))

        st.write("Complete data")
        st.dataframe(table)

        csv = table.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            "Download CSV",
            data=csv,
            file_name="berlinbot_results.csv",
            mime="text/csv"
        )

    # ---------------------------------------
    # 8. Data quality report
    # ---------------------------------------
    with st.expander("Data quality"):

        st.write(
            "Quality checks for the selected OSM dataset."
        )

        st.dataframe(quality)

    # ---------------------------------------
    # 9. AI chatbot
    # ---------------------------------------
    st.subheader("Ask BerlinBot")

    ctx = chat.build_context(
        src, cat, area_label, ind,
        mtype, key, pts_f, agg, quality
    )

    chat.render_chat(ctx, pdict)
