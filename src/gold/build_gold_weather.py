from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SILVER_WEATHER_DIR = PROJECT_ROOT / "data" / "silver"
GOLD_WEATHER_DIR = PROJECT_ROOT / "data" / "gold"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bygg Gold-väderdata (aggregerad per elområde och dygn)."
    )
    parser.add_argument(
        "--date",
        type=str,
        default=date.today().isoformat(),
        help="Datum i formatet YYYY-MM-DD (standard: dagens datum).",
    )
    return parser.parse_args()


def parse_target_date(target_date: date | str | None) -> date:
    if target_date is None:
        return date.today()
    if isinstance(target_date, date):
        return target_date
    try:
        return date.fromisoformat(target_date)
    except ValueError as exc:
        raise ValueError(
            f"Ogiltigt datumformat '{target_date}'. Använd formatet YYYY-MM-DD."
        ) from exc


def aggregate_weather_by_region(records: list[dict], target_date: date) -> list[dict]:
    if not records:
        return []

    df = pd.DataFrame(records)
    if "region" not in df.columns:
        return []

    df = df.dropna(subset=["region"])
    if df.empty:
        return []

    for col in ("temperature_2m", "wind_speed_10m", "shortwave_radiation"):
        if col not in df.columns:
            df[col] = pd.NA
        df[col] = pd.to_numeric(df[col], errors="coerce")

    gold_rows: list[dict] = []
    for region, group in df.groupby("region", sort=True):
        cities = sorted(group["city"].dropna().unique().tolist()) if "city" in group else []
        temps = group["temperature_2m"].dropna()
        winds = group["wind_speed_10m"].dropna()
        solars = group["shortwave_radiation"].dropna()

        gold_rows.append(
            {
                "date": target_date.isoformat(),
                "region": region,
                "cities": cities,
                "hours_count": int(len(group)),
                "avg_temperature_2m": round(float(temps.mean()), 2) if not temps.empty else None,
                "min_temperature_2m": round(float(temps.min()), 2) if not temps.empty else None,
                "max_temperature_2m": round(float(temps.max()), 2) if not temps.empty else None,
                "avg_wind_speed_10m": round(float(winds.mean()), 2) if not winds.empty else None,
                "max_wind_speed_10m": round(float(winds.max()), 2) if not winds.empty else None,
                "total_shortwave_radiation": round(float(solars.sum()), 2) if not solars.empty else None,
            }
        )

    return gold_rows


def build_gold_weather_for_date(
    target_date: date | str | None = None,
    silver_dir: Path = SILVER_WEATHER_DIR,
    gold_dir: Path = GOLD_WEATHER_DIR,
) -> tuple[Path, Path]:
    resolved_date = parse_target_date(target_date)
    input_path = silver_dir / f"weather_silver_{resolved_date.isoformat()}.json"
    if not input_path.exists():
        raise FileNotFoundError(
            f"Ingen Silver-väderfil hittades på {input_path} för datum {resolved_date.isoformat()}."
        )

    with input_path.open("r", encoding="utf-8") as f:
        silver_payload = json.load(f)

    records = silver_payload.get("records", [])
    gold_rows = aggregate_weather_by_region(records, resolved_date)

    if not gold_rows:
        raise ValueError(
            f"Inga aggregerade Gold-väderrader kunde byggas för datum {resolved_date.isoformat()}."
        )

    gold_dir.mkdir(parents=True, exist_ok=True)
    json_path = gold_dir / f"weather_gold_{resolved_date.isoformat()}.json"
    parquet_path = gold_dir / f"weather_gold_{resolved_date.isoformat()}.parquet"

    gold_payload = {
        "source": "open-meteo",
        "layer": "gold",
        "date": resolved_date.isoformat(),
        "region_count": len(gold_rows),
        "regions": gold_rows,
    }

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(gold_payload, f, ensure_ascii=False, indent=2)

    pd.DataFrame(gold_rows).to_parquet(parquet_path, index=False)

    return json_path, parquet_path


def main() -> None:
    args = parse_args()
    target_date = parse_target_date(args.date)
    json_path, parquet_path = build_gold_weather_for_date(target_date)
    print(f"Klar! Sparade Gold-väderdata till {json_path} och {parquet_path}.")


if __name__ == "__main__":
    main()