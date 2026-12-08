# Retail Demand Forecasting System

Chronological Retail Demand Forecasting & Inventory Safety-Stock Control Tower trained on real Kaggle Walmart Retail Store data (`yasserh/walmart-dataset`) across 45 stores, featuring strict chronological 80/20 evaluation, lag/rolling & cyclical calendar features, safety-stock & reorder-point simulation, and a Three.js 3D Store × Month × Demand surface.

## Quickstart
```bash
pip install -r requirements.txt
python scripts/fetch_data.py
python -m src.demand_engine
uvicorn app:app --host 127.0.0.1 --port 8027
```

## Verification
```bash
python -m pytest -v
```
