from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from src.demand_engine import DemandForecastService

PROJECT_ROOT = Path(__file__).resolve().parent
app = FastAPI(title="Retail Demand Forecasting System", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(PROJECT_ROOT / "static")), name="static")
templates = Jinja2Templates(directory=str(PROJECT_ROOT / "templates"))

_service: DemandForecastService | None = None


def get_service() -> DemandForecastService:
    global _service
    if _service is None:
        _service = DemandForecastService(PROJECT_ROOT)
    return _service


class ForecastRequest(BaseModel):
    store: int = Field(ge=1, le=100)
    week_of_year: int = Field(ge=1, le=52)
    is_holiday: int = Field(ge=0, le=1)
    temperature: float = Field(ge=-20.0, le=120.0)
    lead_time_days: int = Field(default=7, ge=1, le=30)
    service_level_z: float = Field(default=1.65, ge=0.5, le=3.5)


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    svc = get_service()
    return templates.TemplateResponse(request, "index.html", {"metrics": svc.metrics})


@app.get("/api/health")
async def health():
    svc = get_service()
    return {
        "status": "ok",
        "records": svc.metrics["total_records"],
        "stores": svc.metrics["num_stores"],
        "best_model": svc.metrics["best_model"],
        "mape_pct": svc.metrics["mape_pct"],
        "r2": svc.metrics["r2"],
    }


@app.get("/api/metrics")
async def metrics():
    svc = get_service()
    return JSONResponse(svc.metrics)


@app.post("/api/forecast")
async def forecast(payload: ForecastRequest):
    svc = get_service()
    try:
        return svc.forecast(
            store=payload.store,
            week_of_year=payload.week_of_year,
            is_holiday=payload.is_holiday,
            temperature=payload.temperature,
            lead_time_days=payload.lead_time_days,
            service_level_z=payload.service_level_z,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
