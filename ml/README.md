# Bengaluru Flood Resilience & Mobility Decision System — Module 1: Flood Intelligence

Covers methodology **Step 1 (Data Collection)**, **Step 2 (Preprocessing & Integration)**, **Module 1 (Flood Intelligence: RF / Gradient Boosting)** and **Step 4 (Model Evaluation & Validation)**, plus a what-if function that Modules 2–7 can call.

## Quick start
```bash
pip install -r requirements.txt
python src/build_dataset.py      # Step 1+2  -> data/processed/*.csv + data/drainage/*.csv
python src/train.py              # Module 1  -> models/, outputs/  (~2 min)
python src/predict.py --rain 150 --drain-upgrade 30 --desilt     # what-if scenario
python src/predict.py --rain 150 --fix-chokes --clear-encroachment  # drainage-network fixes
python src/fetch_drainage_osm.py # optional, needs internet: real drains from OpenStreetMap
```
Or open `Bengaluru_Flood_Intelligence.ipynb` and run all cells (it does the same with explanations and charts).

## Dataset
* **881 grid cells** (~1 km × 1 km) covering the city, **80 storms (2015–2024)** → **70,480 rows**
* 34 features per cell: elevation, slope, low-lying depth, **13 drainage-network features** (see below), lake distance/area/encroachment, impervious & green cover, land use, population density, road density, hospital access, historical flood count
* Per-storm features: 24 h rainfall, peak hourly rainfall, 3-day antecedent rainfall, month
* Targets: `flooded` (0/1) and `severity` (0 none · 1 minor <15 cm · 2 moderate 15–45 cm · 3 severe >45 cm)
* Real anchors: 12 primary storm-water drains (rajakaluves), 40 BBMP/KSNDMC flood hotspots, 24 lakes, 3 primary valleys, 18 hospitals. Simulated: terrain surrogate, drain capacity, per-storm outcomes. See **DATA_SOURCES.md** for what's real, what's simulated, and how to swap in downloaded files.

## Drainage dataset (`src/drainage_data.py` → `data/drainage/`)
A segment-level dataset of Bengaluru's storm-water drain (SWD) network, built like BBMP's 3-level hierarchy:

| Level | Segments | Length | What it is |
|---|---|---|---|
| Primary | 502 | 120 km | 12 rajakaluves along the valleys (K&C, Hebbal, Vrishabhavathi, Madiwala, Bellandur–Varthur, Yelahanka–Jakkur, Hennur–KR Puram …), alignments traced approximately from BBMP valley maps |
| Secondary | 2,249 | 497 km | branch drains joining a primary (simulated) |
| Tertiary | 3,007 | 617 km | roadside / minor feeders (simulated) |

* **`drain_segments.csv`** – one row per ~250 m of drain: type, width, depth, lining, Manning's n, bed slope, silt fraction, years since desilting, encroachment, culverts, choke points, and **capacity (m³/s) from Manning's equation** `Q = (1/n)·A·R^(2/3)·S^(1/2)` with depth reduced by silt and width reduced by encroachment.
* **`cell_drainage.csv`** – the network aggregated to each grid cell → 13 model features: drain length by type, drain density, local drain capacity (mm/hr), silt index, lined fraction, encroached fraction, years since desilting, culvert choke points, **primary-drain load index** (upstream catchment flow ÷ capacity, so downstream reaches like Silk Board / Bellandur overload first), distance to primary drain and to any drain. Two derived features: `drain_backflow_index`, `choke_heavy_rain`.
* **Real data:** `python src/fetch_drainage_osm.py` downloads real drains/canals/streams from OpenStreetMap into `data/raw/osm_drainage.csv`; `build_dataset.py` then uses that geometry instead of the simulated network. A BBMP SWD survey saved as `data/raw/drain_segments.csv` (same columns) takes priority.

**Does the drainage dataset help?** Same Gradient Boosting model, with vs without any drainage information:

| | CV PR-AUC (64 storms) | Test PR-AUC | Test ROC-AUC | Test F1 |
|---|---|---|---|---|
| Without drainage | 0.641 | 0.575 | 0.864 | 0.569 |
| **With drainage dataset** | **0.680** | **0.603** | **0.875** | **0.595** |

The biggest gains are in heavy-rain storms (CV PR-AUC 0.710 → 0.748). See `outputs/figures/07_drainage_network.png`.

## Results (test set = 16 most recent storms the model never saw)
| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|---|
| Logistic Regression (baseline) | 0.935 | 0.633 | 0.525 | 0.574 | 0.870 | 0.576 |
| Random Forest | 0.932 | 0.604 | 0.559 | 0.581 | 0.867 | 0.592 |
| **Gradient Boosting (best)** | 0.934 | 0.614 | 0.577 | **0.595** | **0.876** | **0.604** |

* About 12.7% of cell-storms flood, so accuracy alone is misleading. **PR-AUC and F1 are the main metrics** (a model that always says "no flood" scores ~92% accuracy on the test storms).
* Severity (4-class) macro-F1: **0.569**
* **Validation against real locations:** 65% of the BBMP/KSNDMC hotspots fall inside the model's top 10% risk cells at 100 mm rainfall (random = 10%).
* **Sensitivity:** without the historical-flood features, PR-AUC holds at 0.600 and hotspot recall drops to 47.5%, so the physical features carry most of the signal.
* **Top drivers:** rain in excess of drain capacity (built from the drainage dataset), 24 h rainfall, low-lying terrain, proximity to known hotspots, distance to primary drains, primary-drain backflow.
* **Zone ranking (100 mm):** Mahadevapura comes out most at risk, which matches BBMP's own reporting.
* **What-if (150 mm):** 30% drain upgrade + desilting cuts flooded cells 579 → 497; adding culvert replacement and encroachment removal brings it to 455.
* *Numbers changed from the earlier version because (1) the drainage dataset was added and (2) a bug was fixed: storms were meant to span 2015–2024 but all fell in 2015–2019.*

## Files
```
src/reference_data.py     real hotspots, lakes, hospitals, zones
src/build_dataset.py      Step 1+2: grid, layers, storms, labels
src/features.py           feature engineering
src/drainage_data.py      drainage dataset: SWD network, Manning capacity, per-cell drainage features
src/fetch_drainage_osm.py download real drains from OpenStreetMap (needs internet)
src/train.py              Module 1 training, tuning, evaluation, figures
src/predict.py            FloodPredictor: what-if scenarios & interventions (for Modules 5-7)
src/real_data_loaders.py  merge real KML/CSV downloads from data/raw/
data/processed/           grid_cells.csv, flood_events.csv
data/drainage/            drain_segments.csv (drainage dataset), cell_drainage.csv (per-cell features)
models/flood_model.joblib flood + severity models, threshold, feature list
outputs/cell_risk_scores.csv   hand-off to Modules 2-7 (risk per cell at 50/100/150/200 mm)
outputs/metrics.json, model_comparison.csv, figures/*.png
PROMPTS.md                ready-to-use prompts for building the remaining modules
```

## Methodology notes (for the report / viva)
* **No leakage:** cross-validation uses GroupKFold by storm, and the test set is the most recent storms (time-based split).
* **Threshold:** chosen to maximise F1 on out-of-fold predictions, not on the test set.
* **Confidence score:** 1 − normalised entropy of the severity probabilities (1 = model is sure).
* **XGBoost:** `train.py` uses it automatically if `pip install xgboost` is available; otherwise it uses sklearn's HistGradientBoosting (same algorithm family).
