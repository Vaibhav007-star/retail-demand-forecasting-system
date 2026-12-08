from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def build_demand_artifacts(project_root: Path) -> dict[str, Any]:
    raw_csv = project_root / "data" / "raw" / "walmart_sales.csv"
    if not raw_csv.exists():
        raise FileNotFoundError(f"Missing raw Walmart sales CSV at {raw_csv}. Run scripts/fetch_data.py first.")

    proc_dir = project_root / "data" / "processed"
    proc_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(raw_csv)
    df["Date"] = pd.to_datetime(df["Date"], format="%d-%m-%Y")
    df = df.sort_values(["Store", "Date"]).reset_index(drop=True)

    # Calendar + cyclical features
    df["month"] = df["Date"].dt.month
    df["week_of_year"] = df["Date"].dt.isocalendar().week.astype(int)
    df["sin_week"] = np.sin(2.0 * np.pi * df["week_of_year"] / 52.0)
    df["cos_week"] = np.cos(2.0 * np.pi * df["week_of_year"] / 52.0)

    # Strictly causal per-store lag & rolling features
    grp = df.groupby("Store", sort=False)["Weekly_Sales"]
    df["lag_1"] = grp.shift(1)
    df["lag_4"] = grp.shift(4)
    df["rolling_mean_4"] = grp.transform(lambda s: s.shift(1).rolling(4).mean())
    df["rolling_std_4"] = grp.transform(lambda s: s.shift(1).rolling(4).std()).fillna(0.0)

    model_df = df.dropna(subset=["lag_1", "lag_4", "rolling_mean_4"]).reset_index(drop=True)

    cat_cols = ["Store"]
    num_cols = [
        "Holiday_Flag",
        "Temperature",
        "Fuel_Price",
        "CPI",
        "Unemployment",
        "month",
        "week_of_year",
        "sin_week",
        "cos_week",
        "lag_1",
        "lag_4",
        "rolling_mean_4",
        "rolling_std_4",
    ]

    unique_dates = np.sort(model_df["Date"].unique())
    cutoff_date = unique_dates[int(len(unique_dates) * 0.8)]
    train_mask = model_df["Date"] < cutoff_date
    test_mask = ~train_mask

    X_train = model_df.loc[train_mask, cat_cols + num_cols]
    y_train = model_df.loc[train_mask, "Weekly_Sales"].to_numpy(dtype=np.float64)
    X_test = model_df.loc[test_mask, cat_cols + num_cols]
    y_test = model_df.loc[test_mask, "Weekly_Sales"].to_numpy(dtype=np.float64)

    pre = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
            ("num", StandardScaler(), num_cols),
        ]
    )

    candidates = {
        "Ridge": Ridge(alpha=5.0),
        "HistGradientBoostingRegressor": HistGradientBoostingRegressor(
            max_iter=240, max_depth=6, learning_rate=0.05, random_state=42
        ),
    }

    benchmarks = []
    best_name = ""
    best_rmse = float("inf")
    best_pipe: Pipeline | None = None
    best_pred: np.ndarray | None = None

    for name, est in candidates.items():
        pipe = Pipeline([("prep", pre), ("reg", est)])
        pipe.fit(X_train, y_train)
        pred = pipe.predict(X_test)
        mae = float(mean_absolute_error(y_test, pred))
        rmse = float(np.sqrt(mean_squared_error(y_test, pred)))
        mape = float(mean_absolute_percentage_error(y_test, pred) * 100.0)
        r2 = float(r2_score(y_test, pred))
        benchmarks.append(
            {
                "model": name,
                "mae": round(mae, 2),
                "rmse": round(rmse, 2),
                "mape_pct": round(mape, 2),
                "r2": round(r2, 4),
            }
        )
        if rmse < best_rmse:
            best_rmse = rmse
            best_name = name
            best_pipe = pipe
            best_pred = pred

    assert best_pipe is not None and best_pred is not None
    best_bench = next(b for b in benchmarks if b["model"] == best_name)

    # Aggregate test series (Actual vs Predicted across all stores per week)
    test_eval = model_df.loc[test_mask, ["Date", "Weekly_Sales"]].copy()
    test_eval["Predicted"] = best_pred
    weekly_series = (
        test_eval.groupby("Date", as_index=False)
        .agg(actual=("Weekly_Sales", "sum"), predicted=("Predicted", "sum"))
        .sort_values("Date")
    )
    forecast_series = [
        {
            "date": r["Date"].strftime("%Y-%m-%d"),
            "actual": round(float(r["actual"]), 2),
            "predicted": round(float(r["predicted"]), 2),
        }
        for _, r in weekly_series.iterrows()
    ]

    # Store baselines for interactive simulation
    store_profiles: dict[str, dict[str, Any]] = {}
    for store_id, grp_df in model_df.groupby("Store"):
        latest = grp_df.iloc[-1]
        store_profiles[str(int(store_id))] = {
            "store": int(store_id),
            "avg_weekly_sales": round(float(grp_df["Weekly_Sales"].mean()), 2),
            "std_weekly_sales": round(float(grp_df["Weekly_Sales"].std()), 2),
            "lag_1": round(float(latest["Weekly_Sales"]), 2),
            "lag_4": round(float(grp_df.iloc[-4]["Weekly_Sales"]) if len(grp_df) >= 4 else float(latest["Weekly_Sales"]), 2),
            "rolling_mean_4": round(float(grp_df.tail(4)["Weekly_Sales"].mean()), 2),
            "rolling_std_4": round(float(grp_df.tail(4)["Weekly_Sales"].std()), 2),
            "fuel_price": round(float(latest["Fuel_Price"]), 3),
            "cpi": round(float(latest["CPI"]), 3),
            "unemployment": round(float(latest["Unemployment"]), 3),
        }

    # Holiday vs Non-Holiday EDA
    hol_yes = float(df[df["Holiday_Flag"] == 1]["Weekly_Sales"].mean())
    hol_no = float(df[df["Holiday_Flag"] == 0]["Weekly_Sales"].mean())

    # 3D surface grid: Store (1..45) x Month (1..12) -> avg weekly demand
    surf_grp = (
        df.groupby(["Store", "month"], as_index=False)["Weekly_Sales"]
        .mean()
        .sort_values(["Store", "month"])
    )
    surface_3d = [
        {
            "store": int(r["Store"]),
            "month": int(r["month"]),
            "demand": round(float(r["Weekly_Sales"]), 2),
        }
        for _, r in surf_grp.iterrows()
    ]

    metrics = {
        "dataset": "yasserh/walmart-dataset",
        "total_records": int(len(df)),
        "num_stores": int(df["Store"].nunique()),
        "train_records": int(len(X_train)),
        "test_records": int(len(X_test)),
        "cutoff_date": pd.Timestamp(cutoff_date).strftime("%Y-%m-%d"),
        "best_model": best_name,
        "mae": best_bench["mae"],
        "rmse": best_bench["rmse"],
        "mape_pct": best_bench["mape_pct"],
        "r2": best_bench["r2"],
        "benchmarks": benchmarks,
        "avg_holiday_sales": round(hol_yes, 2),
        "avg_non_holiday_sales": round(hol_no, 2),
        "holiday_lift_pct": round(((hol_yes - hol_no) / hol_no) * 100.0, 2),
        "forecast_series": forecast_series,
        "store_profiles": store_profiles,
        "stores": sorted([int(k) for k in store_profiles.keys()]),
        "surface_3d": surface_3d,
    }

    with (proc_dir / "demand_metrics.json").open("w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    with (proc_dir / "demand_model.pkl").open("wb") as f:
        pickle.dump(best_pipe, f)

    print(
        f"Built Retail Demand Forecaster: {len(df):,} records across {df['Store'].nunique()} stores, "
        f"{best_name} MAPE={best_bench['mape_pct']}% R2={best_bench['r2']:.4f}"
    )
    return metrics


class DemandForecastService:
    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root
        proc_dir = project_root / "data" / "processed"
        if not (proc_dir / "demand_metrics.json").exists():
            build_demand_artifacts(project_root)

        self.metrics: dict[str, Any] = json.loads((proc_dir / "demand_metrics.json").read_text(encoding="utf-8"))
        with (proc_dir / "demand_model.pkl").open("rb") as f:
            self.model: Pipeline = pickle.load(f)

    def forecast(
        self,
        store: int,
        week_of_year: int,
        is_holiday: int,
        temperature: float,
        lead_time_days: int = 7,
        service_level_z: float = 1.65,
    ) -> dict[str, Any]:
        prof = self.metrics["store_profiles"].get(str(store))
        if prof is None:
            raise KeyError(f"Unknown store={store}")

        month = max(1, min(12, int(np.ceil(week_of_year / 4.34))))
        row = pd.DataFrame(
            [
                {
                    "Store": store,
                    "Holiday_Flag": int(is_holiday),
                    "Temperature": float(temperature),
                    "Fuel_Price": prof["fuel_price"],
                    "CPI": prof["cpi"],
                    "Unemployment": prof["unemployment"],
                    "month": month,
                    "week_of_year": int(week_of_year),
                    "sin_week": float(np.sin(2.0 * np.pi * week_of_year / 52.0)),
                    "cos_week": float(np.cos(2.0 * np.pi * week_of_year / 52.0)),
                    "lag_1": prof["lag_1"],
                    "lag_4": prof["lag_4"],
                    "rolling_mean_4": prof["rolling_mean_4"],
                    "rolling_std_4": prof["rolling_std_4"],
                }
            ]
        )
        pred_weekly = max(1000.0, float(self.model.predict(row)[0]))
        daily_demand = pred_weekly / 7.0
        daily_std = prof["std_weekly_sales"] / np.sqrt(7.0)
        safety_stock = float(service_level_z * daily_std * np.sqrt(max(1, lead_time_days)))
        reorder_point = float(daily_demand * lead_time_days + safety_stock)
        mae = float(self.metrics["mae"])

        return {
            "store": store,
            "month": month,
            "week_of_year": week_of_year,
            "forecast_weekly_demand": round(pred_weekly, 2),
            "daily_demand": round(daily_demand, 2),
            "safety_stock": round(safety_stock, 2),
            "reorder_point": round(reorder_point, 2),
            "band_low": round(max(0.0, pred_weekly - mae), 2),
            "band_high": round(pred_weekly + mae, 2),
        }


if __name__ == "__main__":
    build_demand_artifacts(Path(__file__).resolve().parent.parent)
