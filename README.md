# Bengaluru Flood Resilience & Mobility Decision Support System

## 1. Project Overview

The **Bengaluru Flood Resilience & Mobility Decision Support System** is a GIS- and AI-powered platform designed to analyze urban flood susceptibility, understand its impact on road transportation and emergency accessibility, and identify infrastructure interventions that can improve urban resilience.

The system integrates geographical data, machine learning, road-network analysis, flood-disruption simulation, and optimization techniques to provide a comprehensive view of how urban flooding can affect Bengaluru's mobility infrastructure.

It will provide an interactive map where users can explore flood-prone locations, examine vulnerable road segments, simulate road disruptions, analyze accessibility to essential services, and compare possible mitigation strategies.

The ultimate objective is to move beyond simply identifying flood-prone locations and build a decision-support system that evaluates the consequences of flooding and helps prioritize infrastructure improvements.

---

## 2. Problem Statement

Bengaluru experiences recurring urban flooding due to multiple interconnected factors, including:

- Rapid urbanization and expansion of built-up areas.
- Reduction and encroachment of lakes and wetlands.
- Inadequate or obstructed stormwater drainage systems.
- Increased surface runoff due to impervious surfaces.
- Changes in natural drainage patterns.
- Low-lying geographical regions.
- Extreme rainfall events.

Urban flooding can disrupt road connectivity, increase travel times, isolate residential areas, and restrict access to essential facilities such as hospitals and emergency services.

Existing flood-risk maps primarily help identify vulnerable locations. However, identifying a flood-prone location alone does not explain how flooding affects the wider transportation network.

There is a need for an integrated system that connects flood susceptibility with transportation disruption, emergency accessibility, and infrastructure investment planning.

---

## 3. Project Objectives

1. Identify and visualize historically reported flood-prone locations across Bengaluru.
2. Analyze geographical and environmental factors associated with urban flood susceptibility.
3. Develop a machine-learning-based susceptibility assessment where reliable training and validation data are available.
4. Identify potentially vulnerable road segments by combining geographical and flood-risk information.
5. Simulate road disruptions under different hypothetical flooding scenarios.
6. Analyze changes in road connectivity and travel accessibility.
7. Evaluate the accessibility of hospitals and other essential facilities during disruptions.
8. Identify critical road segments whose disruption has a significant impact on urban mobility.
9. Develop a budget-constrained optimization system for prioritizing infrastructure interventions.
10. Provide an interactive dashboard for visualizing results and comparing scenarios.

---

# 4. Proposed System Features

## 4.1 Interactive Bengaluru Flood-Risk Map

Develop an interactive geographical interface that displays important spatial information about Bengaluru.

### Features

- Display historically reported flood-prone locations.
- Visualize primary, secondary, and tertiary stormwater drains where data is available.
- Display road networks and important intersections.
- Show water bodies, lakes, and wetlands.
- Display elevation and low-lying regions.
- Visualize land-use and land-cover information where available.
- Display hospitals, clinics, fire stations, and other essential facilities.
- Provide interactive map markers and location information.
- Allow users to enable or disable individual geographical layers.
- Support location search and map navigation.
- Provide legends explaining different geographical layers.

**Expected output:** An interactive map that provides a geographical overview of flood-related infrastructure and vulnerability across the selected Bengaluru study area.

## 4.2 Geospatial Data Analysis

Analyze the relationship between geographical characteristics and potential flood susceptibility.

### Features

- Elevation and terrain analysis.
- Slope and low-lying area identification.
- Distance from stormwater drains.
- Distance from lakes and water bodies.
- Rainfall data analysis.
- Land-use and land-cover analysis.
- Identification of impervious surfaces where suitable imagery is available.
- Spatial overlay of flood locations, roads, drains, and geographical features.
- Identification of areas where multiple vulnerability factors overlap.

### Tools

- QGIS
- GeoPandas
- Shapely
- Rasterio
- NumPy
- GDAL

**Expected output:** Clean geographical datasets and spatial features that can be used for susceptibility assessment and road-network analysis.

## 4.3 Machine Learning-Based Flood Susceptibility Assessment

Develop a model or assessment framework to estimate the relative susceptibility of geographical locations to urban flooding.

### Potential input features

- Elevation.
- Slope.
- Rainfall characteristics.
- Distance from drainage infrastructure.
- Distance from water bodies.
- Land-use and land-cover characteristics.
- Historical flood-location information.
- Surface characteristics and imperviousness, where available.

### Proposed models

- Logistic Regression.
- Random Forest.
- XGBoost.

### Features

- Feature engineering and preprocessing.
- Model training and validation.
- Comparison of multiple algorithms.
- Feature-importance analysis.
- Susceptibility score generation.
- Spatial visualization of model outputs.
- Model uncertainty and limitations reporting.
- Identification of geographical factors contributing to higher susceptibility.

### Model evaluation

- Precision.
- Recall.
- F1-score.
- ROC-AUC, where appropriate.
- Confusion matrix.
- Spatial validation where possible.
- Probability calibration if calibrated probabilities are reported.

**Expected output:** A geographical susceptibility layer that assigns a risk score to selected locations or road segments.

**Important:** A susceptibility model identifies relative vulnerability based on available geographical and historical information. It should not be presented as a real-time flood forecasting system. Reliable time-dependent forecasting would require suitable rainfall forecasts, observed water levels, hydrological modelling, and validation data.

If reliable flood and non-flood labels are unavailable, an exploratory susceptibility index should be developed instead of claiming that an unvalidated supervised model predicts floods.

## 4.4 Road-Network Mapping and Analysis

Represent Bengaluru's road infrastructure as a graph to understand transportation connectivity.

### Features

- Extract road-network data from OpenStreetMap.
- Represent intersections as graph nodes.
- Represent road segments as graph edges.
- Store road attributes such as:
  - Road length.
  - Road classification.
  - Travel-time estimates.
  - Direction of travel.
  - Road identifiers.
- Generate a directed graph where necessary to represent one-way roads.
- Identify connected components.
- Analyze road-network connectivity.
- Calculate shortest and fastest routes.
- Identify alternative routes between locations.

### Algorithms

- Dijkstra's shortest-path algorithm.
- A* search algorithm.
- Breadth-First Search.
- Connected Components.
- Betweenness Centrality.

### Tools

- OSMnx.
- NetworkX.
- GeoPandas.

**Expected output:** A graph representation of the selected Bengaluru road network that supports route calculation, disruption simulation, and connectivity analysis.

## 4.5 Flood-Related Road Disruption Simulation

Simulate how hypothetical flood-related road disruptions can affect transportation.

### Features

- Select individual road segments for disruption.
- Simulate complete road closures.
- Simulate partial disruptions using increased travel costs.
- Define multiple disruption scenarios.
- Compare normal road-network conditions with disrupted conditions.
- Recalculate routes after disruptions.
- Identify alternative routes.
- Detect disconnected locations.
- Calculate additional travel distance.
- Calculate additional travel time.
- Identify areas with significantly reduced connectivity.

### Proposed scenarios

**Scenario 1 — Normal conditions**

All selected roads remain available, providing the baseline road-network configuration.

**Scenario 2 — Mild disruption**

A limited number of vulnerable road segments receive increased travel costs or become unavailable.

**Scenario 3 — Moderate disruption**

Multiple vulnerable road segments are disrupted, creating substantial detours and accessibility changes.

**Scenario 4 — Severe disruption**

Several important road connections are unavailable, potentially disconnecting parts of the network.

**Expected output:** A simulation engine that demonstrates how different road-disruption assumptions affect transportation connectivity and accessibility.

These scenarios represent simulations, not confirmed historical or live road closures.

## 4.6 Emergency and Essential-Service Accessibility Analysis

Evaluate how road disruptions affect access to important facilities.

### Facilities to consider

- Hospitals.
- Clinics.
- Fire stations.
- Emergency services.
- Other essential public facilities where reliable geographical data is available.

### Features

- Identify residential or representative origin locations.
- Calculate baseline travel time to essential facilities.
- Recalculate travel times under disruption scenarios.
- Identify locations that become unreachable.
- Measure changes in accessibility.
- Identify hospitals with reduced reachable coverage.
- Compare accessibility before and after disruptions.
- Identify areas that experience disproportionately large accessibility losses.

### Potential metrics

- Average travel-time increase.
- Percentage of origins that can reach a hospital.
- Number of unreachable origins.
- Number of accessible hospitals.
- Change in travel distance.
- Percentage of selected origins exceeding a defined travel-time threshold.

**Expected output:** An accessibility assessment showing how flood-related disruptions could affect access to essential services.

## 4.7 Critical Road Identification and Vulnerability Ranking

Identify road segments that have a significant effect on the overall transportation network.

### Features

- Rank road segments based on their susceptibility scores.
- Analyze network centrality.
- Identify roads with limited alternative routes.
- Evaluate the consequences of individual road failures.
- Measure changes in network connectivity.
- Identify road segments that affect access to multiple essential facilities.
- Generate a critical-road ranking.

### Potential ranking factors

- Flood susceptibility score.
- Road-network centrality.
- Number of affected origins.
- Impact on hospital accessibility.
- Alternative-route availability.
- Increase in average travel time after disruption.

**Expected output:** A ranked list and geographical visualization of road segments that deserve attention because of their vulnerability or network importance.

## 4.8 Infrastructure Mitigation and Budget Optimization

Develop an optimization framework to prioritize potential infrastructure interventions.

The objective is to identify intervention combinations that provide the greatest improvement in transportation accessibility under a specified budget.

### Candidate interventions

- Prioritizing drainage improvements near vulnerable roads.
- Improving drainage capacity at selected locations.
- Protecting critical road connections.
- Improving alternative road connectivity.
- Prioritizing infrastructure upgrades near essential facilities.
- Other interventions supported by available evidence and cost assumptions.

### Features

- Define candidate intervention locations.
- Assign estimated or hypothetical intervention costs.
- Define a total available budget.
- Evaluate the expected effect of each intervention under selected scenarios.
- Select intervention combinations within the budget.
- Rank interventions based on their estimated benefits.
- Compare different budget levels.
- Compare optimized interventions with baseline strategies.
- Display the expected improvement in accessibility.

### Potential optimization objectives

- Minimize total travel time to essential facilities.
- Maximize the number of reachable residential origins.
- Minimize the number of disconnected origins.
- Maximize accessibility improvement under a fixed budget.
- Improve accessibility across multiple disruption scenarios.

### Proposed algorithms and tools

- Greedy optimization.
- Integer Linear Programming.
- OR-Tools.
- SciPy Optimization.

**Expected output:** A budget-aware mitigation recommendation system that explains which interventions should receive priority and what improvements are expected under the stated assumptions.

The initial version should use transparent scenario assumptions. It should not claim that an intervention physically prevents flooding unless its hydraulic impact has been independently modelled and validated.

## 4.9 Scenario Comparison Dashboard

Provide a dashboard for comparing different flood-disruption and intervention scenarios.

### Features

- Select a geographical study area.
- Select a disruption scenario.
- Compare normal and disrupted road networks.
- Compare travel times and distances.
- Visualize changes in hospital accessibility.
- Display affected road segments.
- Display critical road rankings.
- Compare different intervention portfolios.
- Compare different budget allocations.
- Display charts and geographical summaries.
- Provide explanations of the results.

### Suggested dashboard metrics

- Total affected road segments.
- Number of disconnected locations.
- Average additional travel time.
- Average additional travel distance.
- Hospital accessibility percentage.
- Number of affected essential facilities.
- Network connectivity changes.
- Estimated intervention cost.
- Accessibility improvement after interventions.

## 4.10 Reports and Data Export

Allow users to generate useful summaries from the analysis.

### Features

- Export selected geographical layers as GeoJSON.
- Export road-risk scores as CSV.
- Export scenario results.
- Generate summary reports.
- Display intervention rankings.
- Include charts and maps in reports.
- Document the assumptions and data sources used.

---

# 5. Advanced Features and Future Enhancements

These features can be considered after the core application is functional.

## 5.1 Uncertainty-Aware Scenario Analysis

Instead of evaluating only one disruption configuration, evaluate multiple plausible disruption patterns.

- Generate alternative disruption scenarios.
- Compare accessibility across scenarios.
- Identify interventions that perform consistently well.
- Analyze sensitivity to uncertain road closures and risk scores.
- Identify locations that remain vulnerable across multiple scenarios.

## 5.2 Equity-Based Accessibility Analysis

Analyze whether disruptions disproportionately affect particular geographical areas.

- Compare accessibility across wards.
- Identify underserved areas.
- Analyze access differences between geographical regions.
- Prioritize interventions that improve accessibility in poorly connected areas.

Population-weighted analysis should be added only when suitable population data is available.

## 5.3 Historical Flood Event Analysis

Where historical event information is available:

- Select a documented flood event.
- Analyze the associated rainfall and affected locations.
- Compare available historical observations with model or simulation outputs.
- Evaluate whether the proposed system reproduces known impacts.

This feature requires sufficiently detailed historical observations and should not be inferred from undated flood-hotspot points.

## 5.4 Rainfall-Based Scenario Configuration

Allow users to configure rainfall-related scenarios using suitable historical or forecast rainfall data.

- Select rainfall conditions.
- Compare scenarios with different rainfall assumptions.
- Examine how rainfall inputs relate to susceptibility assessments.
- Connect rainfall scenarios to road-disruption simulations through a documented modelling method.

## 5.5 Live Information Integration

Potential future integration with reliable external sources:

- Weather information.
- Rainfall observations.
- Official flood or emergency alerts.
- Verified road-closure information.
- Government infrastructure datasets.

This requires available APIs or authorized data access and should be treated as a future enhancement.

---

# 6. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| GIS software | QGIS |
| Geospatial processing | GeoPandas, Shapely, Rasterio, GDAL |
| Data analysis | Pandas, NumPy |
| Machine learning | Scikit-learn, XGBoost |
| Road-network extraction | OSMnx |
| Graph analysis | NetworkX |
| Optimization | OR-Tools, SciPy |
| Backend | FastAPI |
| API validation | Pydantic |
| Database | PostgreSQL |
| Spatial database extension | PostGIS |
| Frontend | React |
| Interactive mapping | Leaflet |
| Map data | OpenStreetMap |
| Visualization | Plotly |
| Testing | Pytest |
| Containerization | Docker |
| Version control | Git and GitHub |

---

# 7. Dataset Sources

The following sources can be used to collect the initial geographical and environmental datasets.

| Dataset | Source |
|---|---|
| Bengaluru flood-prone locations | https://data.opencity.in/dataset/flooding-locations-in-bengaluru-urban |
| Bengaluru stormwater drains | https://data.opencity.in/dataset/bengaluru-stormwater-drains-maps |
| BBMP datasets | https://data.opencity.in/dataset/?organization=bruhat-bengaluru-mahanagara-palike |
| Bengaluru Urban Information System | https://wgbis.ces.iisc.ac.in/sdss/BUiS/ |
| OpenStreetMap | https://www.openstreetmap.org/ |
| Geofabrik India road extracts | https://download.geofabrik.de/asia/india.html |
| IMD rainfall data | https://www.imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html |
| ERA5-Land | https://cds.climate.copernicus.eu/ |
| NASA SRTM elevation data | https://www.earthdata.nasa.gov/data/instruments/srtm |
| Copernicus Sentinel data | https://dataspace.copernicus.eu/ |
| Census of India | https://censusindia.gov.in/ |
| Bengaluru Climate Action and Resilience Plan | https://data.opencity.in/dataset/bengaluru-climate-action-and-resilience-plan-bcap |

### Dataset validation requirements

Before using a dataset:

1. Verify its source and publication date.
2. Inspect its spatial coverage.
3. Identify its coordinate reference system.
4. Check missing values and duplicate records.
5. Verify geometry validity.
6. Understand its licence and attribution requirements.
7. Check whether it contains historical observations, estimates, or model outputs.
8. Document its limitations.

Not all listed datasets are guaranteed to have complete coverage or directly usable formats.

---

# 8. System Architecture

The application will follow a modular architecture.

### Data Collection Layer

Collect road networks, flood locations, stormwater drains, elevation, rainfall, land-use and essential-facility information.

### Geospatial Processing Layer

Clean, standardize, transform and analyze geographical data. Generate spatial features for modelling and simulation.

### Machine Learning Layer

Develop and evaluate susceptibility models. Generate risk scores and supporting model information.

### Road-Network Analysis Layer

Convert road infrastructure into graph structures. Perform routing, disruption simulation, connectivity analysis and accessibility assessment.

### Optimization Layer

Evaluate intervention combinations and identify cost-effective infrastructure priorities.

### Backend Layer

Use FastAPI to expose data, modelling, simulation and optimization functionality through APIs.

### Frontend Layer

Use React and Leaflet to display interactive geographical layers, scenario controls, charts, routes and recommendations.

### Database Layer

Use PostgreSQL and PostGIS to store geographical information, road data, model outputs, scenarios and analysis results.

---

## Backend data and API workflow

The backend exposes the non-ML analysis pipeline through FastAPI. Start the
PostGIS database and API with `docker compose up --build`; the backend applies
the Alembic schema migration before starting. The API documentation is available
at `http://localhost:8000/docs`.

1. Configure `DATA_ADMIN_API_KEY` in the environment before starting the
   backend. This key is required in the `X-Data-Admin-Key` header for data
   imports and OSM graph downloads. These operations are disabled when no key
   is configured.
2. Build the drivable study-area graph with
   `POST /api/v1/network/build`. With no request body, the configured
   `STUDY_AREA_BBOX` is used. The graph is cached at
   `cache/bengaluru.graphml` relative to the backend working directory (the
   Compose cache volume persists it), and graph edges are upserted to
   `road_segments` with stable segment IDs.
   OpenStreetMap road features are then available from
   `GET /api/v1/map/layers/roads`; routes use `POST /api/v1/network/route`.
3. Import validated GeoJSON layers through
   `POST /api/v1/map/layers/{layer_id}/import`. The request contains `source`,
   `license`, and a `features` array. Supported layers are flood locations,
   stormwater drains, water bodies, facilities, elevation zones, and land use.
   Imports are append-only and limited to 10,000 features per request. Geometry
   is validated as WGS 84 (EPSG:4326), and source/license metadata is retained.
   Candidate interventions can be created through the protected
   `POST /api/v1/optimization/interventions` endpoint.
4. The map API returns the imported PostGIS layers and the cached OSM road graph.
   Simulation and accessibility APIs use the graph plus available facility
   locations; when facility data is missing, hospital accessibility is reported
   as unavailable rather than as a fabricated 100% score. Representative
   origins are sampled from graph nodes because population/ward data is not
   assumed.
   `POST /api/v1/geospatial/point-analysis` reports nearby historical flood
   locations, geodesic distance to drains and water bodies, and any intersecting
   elevation or land-use class. Rainfall and slope are reported unavailable
   until validated raster inputs are supplied.
5. Candidate interventions and their target road-segment IDs are stored in the
   `interventions` table. Greedy and integer-programming optimization maximize
   covered target segments under the budget. This is a transparent planning
   proxy, not a validated estimate of hydraulic flood reduction or travel-time
   benefit. Latest scenario results can be exported as JSON, and map layers as
   GeoJSON or road attributes as CSV.

The susceptibility model and its training/evaluation workflow remain separate.
No live flood forecasting, rainfall integration, or ML prediction behavior is
implied by the road-disruption simulations.

---

# 9. Proposed Implementation Roadmap

## Phase 1 — Project Setup and Data Collection

- Finalize the geographical study area.
- Collect all available datasets.
- Inspect and document data quality.
- Set up the GitHub repository.
- Establish the Python environment.
- Define common data formats and identifiers.

**Deliverable:** Initial dataset collection and project structure.

## Phase 2 — GIS Processing and Mapping

- Clean geographical datasets.
- Standardize coordinate systems.
- Process road and drainage networks.
- Integrate elevation and rainfall information.
- Perform spatial overlays.
- Generate initial flood-location and infrastructure maps.

**Deliverable:** Clean geographical datasets and an initial map.

## Phase 3 — Susceptibility Modelling

- Identify suitable input features.
- Determine whether reliable training labels exist.
- Develop a baseline assessment.
- Train and compare suitable ML models if justified.
- Evaluate model performance.
- Generate susceptibility scores.
- Visualize the resulting geographical layer.

**Deliverable:** Evaluated susceptibility assessment and its associated outputs.

## Phase 4 — Road-Network Analysis

- Extract and process the road network.
- Build the graph representation.
- Implement shortest-path algorithms.
- Calculate baseline routes.
- Integrate road susceptibility information.
- Identify critical road segments.

**Deliverable:** Working road-network analysis engine.

## Phase 5 — Flood-Disruption Simulation

- Define disruption scenarios.
- Simulate road closures and travel-time penalties.
- Calculate alternative routes.
- Measure connectivity changes.
- Analyze accessibility to essential facilities.
- Generate scenario comparison metrics.

**Deliverable:** Working disruption simulation and accessibility engine.

## Phase 6 — Mitigation Optimization

- Define candidate interventions.
- Estimate intervention costs.
- Define optimization objectives.
- Implement budget constraints.
- Compare intervention portfolios.
- Evaluate improvements across multiple scenarios.

**Deliverable:** Working mitigation prioritization and optimization module.

## Phase 7 — Application Development and Integration

- Develop FastAPI endpoints.
- Develop the React frontend.
- Integrate the interactive Leaflet map.
- Connect the GIS and ML outputs.
- Connect the routing and optimization engines.
- Implement scenario controls and visualizations.
- Integrate the database.
- Add export and reporting features.

**Deliverable:** Integrated web application.

## Phase 8 — Testing, Validation and Documentation

- Validate geographical data.
- Evaluate ML performance.
- Test routing algorithms.
- Test simulated disruptions.
- Evaluate optimization results against baselines.
- Test API functionality.
- Test the complete application.
- Document limitations and assumptions.
- Prepare the final presentation and demonstration.

**Deliverable:** Tested application, evaluation report, documentation and final demonstration.

---

# 10. Evaluation and Performance Metrics

The project should be evaluated quantitatively rather than only through screenshots and visual demonstrations.

| Module | Evaluation metrics |
|---|---|
| GIS | Data completeness, geometry validity, spatial alignment |
| Susceptibility model | Precision, recall, F1-score, ROC-AUC where applicable |
| Road network | Route validity, shortest-path correctness |
| Disruption simulation | Detour increase, disconnected locations, network connectivity |
| Accessibility | Travel-time increase, reachable facilities, accessibility percentage |
| Critical-road analysis | Network impact, centrality, affected origins |
| Optimization | Budget compliance, accessibility improvement, comparison with baseline |
| Application | API reliability, response time, functional testing |

### Suggested experimental comparisons

1. Normal road-network conditions versus simulated disruptions.
2. Mild, moderate and severe disruption scenarios.
3. Shortest-distance routes versus fastest-time routes.
4. Accessibility before and after disruptions.
5. High-risk-road prioritization versus network-critical-road prioritization.
6. Optimized interventions versus simple baseline intervention strategies.
7. Intervention performance under multiple disruption scenarios.

---

# 11. Expected Final Deliverables

At the end of the project, the following should be available:

1. A cleaned and documented Bengaluru geographical dataset.
2. An interactive flood and infrastructure map.
3. A flood-susceptibility assessment with evaluation results.
4. A road-network graph and routing engine.
5. A flood-related road-disruption simulation engine.
6. An essential-service accessibility analysis module.
7. A critical-road identification and ranking system.
8. A budget-constrained infrastructure intervention optimizer.
9. A scenario comparison dashboard.
10. A FastAPI backend.
11. A React and Leaflet frontend.
12. A PostgreSQL/PostGIS database.
13. A complete GitHub repository.
14. Technical documentation and project report.
15. Experimental results, evaluation metrics and final demonstration.

---

# 12. References and Research Foundation

The project can build on existing research in urban flooding, remote sensing, hydrological modelling and transportation-network resilience.

### Bengaluru-focused research

- **Urban Floods: Case Study of Bangalore (2009)** — IISc.
  https://wgbis.ces.iisc.ac.in/energy/water/paper/urbanfloods_bangalore/index.htm

- **Conservation of Wetlands to Mitigate Urban Floods (2012)** — IISc.
  https://wgbis.ces.iisc.ac.in/energy/water/paper/teri_urbanfloods/urban_floods.pdf

- **Frequent Floods in Bangalore: Causes and Remedial Measures (2017)** — IISc.
  https://wgbis.ces.iisc.ac.in/energy/water/paper/ETR123/

- **Development of an Urban Flood Model for Bengaluru City, Karnataka, India (2021)**.
  https://civil.iisc.ac.in/~pradeep/wp-content/uploads/2021/06/1441.pdf

### Transportation and accessibility research

- Road accessibility and emergency facility allocation during flooding (2024).
  https://link.springer.com/article/10.1007/s44212-024-00040-0

- Road accessibility assessment during flood events (2025).
  https://doi.org/10.1016/j.ijdrr.2025.105475

- Multi-step flood mitigation optimization in transportation networks (2021).
  https://doi.org/10.1016/j.ijdrr.2021.102439

These studies provide a foundation for understanding the research problem. The project should conduct a more detailed literature review before claiming that any particular combination of features or methods is novel.

---

# 13. Final Project Vision

The proposed system aims to integrate geographical analysis, machine learning, transportation-network simulation and infrastructure optimization into one platform.

Instead of only showing where flooding may occur, it will help answer practical questions:

- Which geographical locations are potentially more susceptible to flooding?
- Which road segments are exposed to higher flood-related vulnerability?
- How could road disruptions affect connectivity across Bengaluru?
- Which residential areas could lose access to hospitals?
- Which roads are most critical to maintaining transportation connectivity?
- What alternative routes could remain available?
- Which infrastructure improvements could produce the greatest accessibility benefits under a limited budget?
- Which interventions remain effective across different disruption scenarios?
