import argparse
from datetime import date
import json
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_WEATHER_DIR = PROJECT_ROOT / "data" / "raw"
SILVER_WEATHER_DIR = PROJECT_ROOT / "data" / "silver"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Transformera rå väderdata till Silver-lagret."
    )
    parser.add_argument(
        "--date",
        type=str,
        default=date.today().isoformat(),
        help="Datum i formatet YYYY-MM-DD (standard: dagens datum).",
    )
    return parser.parse_args()


def parse_target_date(date_str: str) -> date:
    try:
        return date.fromisoformat(date_str)
    except ValueError as exc:
        raise ValueError(
            f"Ogiltigt datumformat '{date_str}'. Använd formatet YYYY-MM-DD."
        ) from exc


def flatten_weather_payload(payload: dict) -> list[dict]:
    raw_response = payload.get("raw_response", {})
    hourly = raw_response.get("hourly", {})

    times = hourly.get("time", [])
    temperatures = hourly.get("temperature_2m", [])
    wind_speeds = hourly.get("wind_speed_10m", [])
    solar_radiation = hourly.get("shortwave_radiation", [])

    if not times:
        return []

    rows: list[dict] = []
    for idx, timestamp in enumerate(times):
        rows.append(
            {
                "date": payload.get("requested_date"),
                "timestamp": timestamp,
                "region": payload.get("region"),
                "city": payload.get("city"),
                "latitude": raw_response.get("latitude", payload.get("latitude")),
                "longitude": raw_response.get("longitude", payload.get("longitude")),
                "temperature_2m": temperatures[idx] if idx < len(temperatures) else None,
                "wind_speed_10m": wind_speeds[idx] if idx < len(wind_speeds) else None,
                "shortwave_radiation": (
                    solar_radiation[idx] if idx < len(solar_radiation) else None
                ),
            }
        )
    return rows


def transform_weather_for_date(
    target_date: date,
    raw_dir: Path = RAW_WEATHER_DIR,
    silver_dir: Path = SILVER_WEATHER_DIR,
) -> tuple[Path, Path]:
    pattern = f"weather_{target_date.isoformat()}_*.json"
    matching_files = sorted(raw_dir.glob(pattern))

    if not matching_files:
        raise FileNotFoundError(
            f"Inga råa väderfiler hittades i {raw_dir} för datum {target_date.isoformat()}."
        )

    all_rows: list[dict] = []
    for file_path in matching_files:
        with file_path.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        all_rows.extend(flatten_weather_payload(payload))

    all_rows.sort(
        key=lambda row: (row["timestamp"], row["region"] or "", row["city"] or "")
    )

    silver_dir.mkdir(parents=True, exist_ok=True)
    json_path = silver_dir / f"weather_silver_{target_date.isoformat()}.json"
    parquet_path = silver_dir / f"weather_silver_{target_date.isoformat()}.parquet"

    silver_payload = {
        "source": "open-meteo",
        "layer": "silver",
        "date": target_date.isoformat(),
        "record_count": len(all_rows),
        "records": all_rows,
    }

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(silver_payload, f, ensure_ascii=False, indent=2)

    df = pd.DataFrame(all_rows)
    for col in (
        "latitude",
        "longitude",
        "temperature_2m",
        "wind_speed_10m",
        "shortwave_radiation",
    ):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df.to_parquet(parquet_path, index=False)

    return json_path, parquet_path


def main() -> None:
    args = parse_args()
    target_date = parse_target_date(args.date)
    json_path, parquet_path = transform_weather_for_date(target_date)
    print(f"Klar! Sparade Silver-väderdata till {json_path} och {parquet_path}.")


if __name__ == "__main__":
    main()