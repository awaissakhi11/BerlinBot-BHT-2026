# BerlinBot – OpenStreetMap Berlin Dashboard

**Course:** Advanced Software Engineering (Level 1)  
**University:** Berliner Hochschule für Technik (BHT)  
**Semester:** Winter 2026/27  
**Project status:** In Progress

## 1. Project Overview

BerlinBot is a Python-based interactive dashboard for exploring OpenStreetMap (OSM) data across Berlin.

The application uses Streamlit, GeoPandas, Folium, and OpenStreetMap datasets to visualize locations and calculate statistics for Berlin's postal-code areas and districts.

**Selected use case:** Family-Friendly Berlin

Our goal is to help families explore Berlin neighbourhoods by comparing the availability of playgrounds and pharmacies.

## 2. Completed Work

### Data Collection

- Implemented `download_osm.py` using OSMnx.
- Downloaded seven OpenStreetMap datasets.
- Converted geographic objects into latitude/longitude coordinates.
- Saved the data as CSV files.

| Category | Downloaded records |
|---|---:|
| Restaurants | 4,751 |
| Cafés | 2,619 |
| Fast food | 2,873 |
| Pharmacies | 673 |
| Supermarkets | 1,380 |
| Playgrounds | 5,561 |
| Charging stations | 1,802 |
| **Total** | **19,659** |

### Geographic Analysis

Implemented functions in `core/methods.py`:

- `load_areas()` – loads Berlin geographic boundaries.
- `load_osm_points()` – converts CSV coordinates into GeoDataFrames.
- `assign_area()` – assigns locations to postal codes and districts.
- `category_options()` and `filter_category()` – filter locations by category.
- `residents_by_area()` – calculates population by area.
- `aggregate()` – calculates location counts and density indicators.

**Verified results:**
- 190 Berlin postal-code areas.
- 12 Berlin districts.
- Three indicators: Number, Number per km², and Number per 10,000 residents.

### Data Quality

Implemented `quality_report()` to check missing names, invalid coordinates, postcode consistency, unmatched postal-code areas, and potential duplicate locations.

The function has been tested using the playground dataset.

### Interactive Maps

Implemented three Folium map types:

1. Choropleth map – colors geographic areas based on indicator values.
2. Heatmap – visualizes concentrations of locations.
3. Clustered point map – groups nearby locations into interactive markers.

Map generation has been tested locally. The Streamlit choropleth and heatmap have also been visually checked.

**Known limitation:** External background map tiles returned access errors. The current application uses `tiles=None`, displaying geographic data without a street-map background.

### Streamlit Dashboard

Implemented the Streamlit interface with:

- Data-source selection
- Category filtering
- Postal-code and district selection
- Indicator selection
- Map-type selection
- Summary statistics
- Data tables and CSV download
- Data-quality reporting
- Chatbot interface

The dashboard has been launched locally at `http://localhost:8501`.

## 3. Work Remaining

### AI Chatbot

- Test the existing OpenAI chatbot integration.
- Ask at least three questions about the displayed statistics.
- Verify at least two chatbot answers against the data table.
- Document the results and any limitations.

### Family-Friendly Berlin Improvements

Implement at least three additional improvements for the selected use case.

Proposed improvements:

1. Family-friendly default filters for playgrounds and pharmacies.
2. District comparisons using population-adjusted indicators.
3. Clearer map presentation and explanations of neighbourhood facilities.

These improvements are planned, not yet implemented.

### Final Testing

- Verify all three map types within Streamlit.
- Test all seven datasets and category filters.
- Confirm correct behaviour for empty datasets and missing values.
- Review the data-quality report across different categories.
- Test chatbot error handling and API-key configuration.

### Deployment and Documentation

- Deploy the application to Streamlit Community Cloud.
- Configure deployment secrets securely.
- Prepare an approximately two-page PDF report.
- Include the use case, improvements, results, limitations, screenshots, and chatbot verification.

## 4. Running the Project Locally

Clone the repository:

```bash
git clone https://github.com/awaissakhi11/BerlinBot-BHT-2026.git
cd BerlinBot-BHT-2026
```

Create and activate a Python environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Run the application:

```bash
python -m streamlit run main.py
```

Open `http://localhost:8501` in your browser.

The downloaded OSM CSV files must be available in `datasets/`. The chatbot additionally requires a valid API key.

## 5. Project Structure

```text
BerlinBot/
├── main.py
├── config.py
├── download_osm.py
├── requirements.txt
├── core/
│   ├── methods.py
│   ├── chat.py
│   └── HelperTools.py
├── datasets/
└── README.md
```

## 6. Team Collaboration

The current implementation is an initial working version, not the final submission.

Team members should continue development through separate Git branches and pull requests, reviewing changes before merging into `main`.

**Submission deadline:** 1 December 2026, 00:00.

**Final deliverables:** GitHub repository link, deployed Streamlit application link, and approximately two-page PDF report.


## Advanced Software Engineering Part II — DDD and TDD

### Bounded Contexts

The project introduces four bounded contexts:

- `data_acquisition` — OSM data acquisition
- `geo_analysis` — Geographic analysis and indicators
- `visualization` — Map visualization
- `chat_assistant` — Chatbot functionality

These packages provide an initial structure for future development.

### Domain Refactoring

The `filter_category()` function was moved from
`core/methods.py` to
`osm_berlin/geo_analysis/domain/filters.py`.

The original module imports the function to preserve
compatibility with the existing Streamlit application.

### Running the Application

```bash
pip install -r requirements.txt
streamlit run main.py
```

### Running Tests

Install pytest if necessary:

```bash
pip install pytest
```

Run the tests from the project root:

```bash
python -m pytest -v
```

The category-filtering test is located at:

`tests/geo_analysis/domain/test_filters.py`

### Documentation

The `docs/` folder contains the project documentation
index and Event Storming board link.
  
