from __future__ import annotations

import shutil
from pathlib import Path
import kagglehub

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"

CANDIDATE_DATASETS = [
    "yasserh/walmart-dataset",
    "devarajv88/walmart-sales-dataset",
]


def fetch_retail_dataset() -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = RAW_DIR / "walmart_sales.csv"
    if target.exists() and target.stat().st_size > 10_000:
        print(f"Dataset already present at {target}")
        return target

    last_err: Exception | None = None
    for slug in CANDIDATE_DATASETS:
        try:
            print(f"Downloading Kaggle dataset: {slug} ...")
            dl_path = Path(kagglehub.dataset_download(slug))
            csvs = sorted(dl_path.rglob("*.csv"), key=lambda p: p.stat().st_size, reverse=True)
            if not csvs:
                raise FileNotFoundError(f"No CSV found in {dl_path}")
            shutil.copy2(csvs[0], target)
            print(f"Copied {csvs[0].name} ({target.stat().st_size:,} bytes) -> {target}")
            return target
        except Exception as exc:
            print(f"Failed {slug}: {exc}")
            last_err = exc

    raise RuntimeError(f"Unable to fetch Retail dataset: {last_err}")


if __name__ == "__main__":
    fetch_retail_dataset()
