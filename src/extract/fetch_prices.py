from __future__ import annotations

from datetime import date, datetime
import json
from pathlib import Path
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REGIONS = ["SE1", "SE2", "SE3", "SE4"]


def _normalize_target_date(target_date: date | str | None = None) -> date:
    if target_date is None:
        return date.today()
    if isinstance(target_date, date):
        return target_date
    return datetime.strptime(target_date, "%Y-%m-%d").date()


def fetch_prices_for_date(
    target_date: date | str | None = None,
    regions: list[str] | None = None,
    output_dir: Path | None = None,
) -> list[Path]:
    resolved_date = _normalize_target_date(target_date)
    resolved_regions = regions if regions is not None else DEFAULT_REGIONS
    raw_dir = output_dir if output_dir is not None else PROJECT_ROOT / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    year = resolved_date.strftime("%Y")
    month_day = resolved_date.strftime("%m-%d")
    date_str = resolved_date.strftime("%Y-%m-%d")

    saved_paths: list[Path] = []

    for region in resolved_regions:
        url = f"https://www.elprisetjustnu.se/api/v1/prices/{year}/{month_day}_{region}.json"
        response = requests.get(url, timeout=30)
        print(f"{region} - Statuskod: {response.status_code}")
        response.raise_for_status()

        data = response.json()
        output_path = raw_dir / f"elpriser_{date_str}_{region}.json"
        output_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"{region} - Sparade rådata till: {output_path}")
        saved_paths.append(output_path)

    return saved_paths


if __name__ == "__main__":
    fetch_prices_for_date()