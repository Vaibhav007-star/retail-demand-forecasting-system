# MASTER_PROMPT — Retail Demand Forecasting System

## Goal
Build a chronological Retail Demand Forecasting & Inventory Safety-Stock System trained on real Kaggle Walmart Retail Store data (`yasserh/walmart-dataset`), using strict chronological train/test splitting and lag/rolling calendar features, paired with a Supply Chain Control Tower UI and Three.js 3D Demand Surface.

## Architecture
- `scripts/fetch_data.py`: Downloads `yasserh/walmart-dataset` via `kagglehub`.
- `src/demand_engine.py`: Builds store-level lag/rolling/calendar features, performs chronological 80/20 split, benchmarks `Ridge` vs `HistGradientBoostingRegressor`, and exports `data/processed/`.
- `app.py`: FastAPI server exposing `/`, `/api/health`, `/api/metrics`, and `/api/forecast`.
- `templates/index.html`, `static/css/demand.css`, `static/js/demand3d.js`, `static/js/demand.js`: Dark-first + light-toggle Control Tower UI with Three.js 3D Store × Week × Demand surface and Chart.js time-series charts.
- `tests/test_demand.py`: FastAPI TestClient verification.
