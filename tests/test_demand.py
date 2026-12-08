from __future__ import annotations

from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def test_health_and_metrics():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["stores"] == 45
    assert data["r2"] > 0.85

    mres = client.get("/api/metrics")
    assert mres.status_code == 200
    mdata = mres.json()
    assert len(mdata["forecast_series"]) > 10
    assert len(mdata["surface_3d"]) == 45 * 12


def test_demand_and_reorder_forecast():
    res = client.post(
        "/api/forecast",
        json={
            "store": 1,
            "week_of_year": 47,
            "is_holiday": 1,
            "temperature": 58.0,
            "lead_time_days": 7,
            "service_level_z": 1.65,
        },
    )
    assert res.status_code == 200
    pdata = res.json()
    assert pdata["forecast_weekly_demand"] > 100000
    assert pdata["reorder_point"] > pdata["safety_stock"] > 0
