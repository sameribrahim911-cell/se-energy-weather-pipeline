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


def flatten_weather_payload(payload: dict) -> pd.DataFrame:
    raw_response = payload.get("raw_response", {})
    hourly = raw_response.get("hourly", {})

    times = hourly.get("time", [])
    if not times:
        return pd.DataFrame()

    df = pd.DataFrame(
        {
            "timestamp": times,
            "temperature_2m": hourly.get("temperature_2m", pd.NA),
            "wind_speed_10m": hourly.get("wind_speed_10m", pd.NA),
            "shortwave_radiation": hourly.get("shortwave_radiation", pd.NA),
        }
    )

    df["date"] = payload.get("requested_date")
    df["region"] = payload.get("region")
    df["city"] = payload.get("city")
    df["latitude"] = raw_response.get("latitude", payload.get("latitude"))
    df["longitude"] = raw_response.get("longitude", payload.get("longitude"))

    for col in ("latitude", "longitude", "temperature_2m", "wind_speed_10m", "shortwave_radiation"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    columns = [
        "date",
        "timestamp",
        "region",
        "city",
        "latitude",
        "longitude",
        "temperature_2m",
        "wind_speed_10m",
        "shortwave_radiation",
    ]
    return df[columns]


def transform_weather_for_date(
    target_date: date,
    raw_dir: Path = RAW_WEATHER_DIR,
    silver_dir: Path = SILVER_WEATHER_DIR,
) -> Path:
    pattern = f"weather_{target_date.isoformat()}_*.json"
    matching_files = sorted(raw_dir.glob(pattern))

    if not matching_files:
        raise FileNotFoundError(
            f"Inga råa väderfiler hittades i {raw_dir} för datum {target_date.isoformat()}."
        )

    frames: list[pd.DataFrame] = []
    for file_path in matching_files:
        with file_path.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        frame = flatten_weather_payload(payload)
        if not frame.empty:
            frames.append(frame)

    if frames:
        silver_df = pd.concat(frames, ignore_index=True)
        silver_df = silver_df.sort_values(
            by=["timestamp", "region", "city"],
            na_position="last",
            kind="mergesort",
        ).reset_index(drop=True)
        records = silver_df.where(pd.notna(silver_df), None).to_dict(orient="records")
    else:
        records = []

    silver_dir.mkdir(parents=True, exist_ok=True)
    output_path = silver_dir / f"weather_silver_{target_date.isoformat()}.json"

    silver_payload = {
        "source": "open-meteo",
        "layer": "silver",
        "date": target_date.isoformat(),
        "record_count": len(records),
        "records": records,
    }

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(silver_payload, f, ensure_ascii=False, indent=2)

    return output_path


def main() -> None:
    args = parse_args()
    target_date = parse_target_date(args.date)
    output_path = transform_weather_for_date(target_date)
    print(f"Klar! Sparade Silver-väderdata till {output_path}.")


if __name__ == "__main__":
    main()