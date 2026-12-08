from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GOLD_DIR = PROJECT_ROOT / "data" / "gold"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Slå ihop Gold-elpriser och Gold-väder per elområde och dygn."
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


def _normalize_date_column(df: pd.DataFrame, fallback_date: date) -> pd.Series:
    if "date" not in df.columns:
        return pd.Series([fallback_date] * len(df), index=df.index, dtype="object")
    parsed = pd.to_datetime(df["date"], errors="coerce").dt.date
    return parsed.fillna(fallback_date)


def _json_default(obj: Any) -> Any:
    if hasattr(obj, "tolist"):
        return obj.tolist()
    if hasattr(obj, "item"):
        return obj.item()
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    return str(obj)


def build_gold_combined_for_date(
    target_date: date | str | None = None,
    gold_dir: Path = GOLD_DIR,
) -> tuple[Path, Path]:
    resolved_date = parse_target_date(target_date)
    date_str = resolved_date.isoformat()
    prices_path = gold_dir / f"elpriser_{date_str}_gold.parquet"
    weather_path = gold_dir / f"weather_gold_{date_str}.parquet"

    if not prices_path.exists():
        raise FileNotFoundError(
            f"Ingen Gold-elprisfil hittades på {prices_path} för datum {date_str}."
        )
    if not weather_path.exists():
        raise FileNotFoundError(
            f"Ingen Gold-väderfil hittades på {weather_path} för datum {date_str}."
        )

    prices_df = pd.read_parquet(prices_path)
    weather_df = pd.read_parquet(weather_path)

    if prices_df.empty or weather_df.empty:
        raise ValueError(
            f"Gold-elpris- eller väderdata är tom för datum {date_str}."
        )

    if "region" not in prices_df.columns or "region" not in weather_df.columns:
        raise ValueError(
            "Både elpris- och väderdata måste innehålla kolumnen 'region'."
        )

    prices_df = prices_df.copy()
    weather_df = weather_df.copy()

    prices_df["region"] = prices_df["region"].astype(str).str.strip()
    weather_df["region"] = weather_df["region"].astype(str).str.strip()
    prices_df["date"] = _normalize_date_column(prices_df, resolved_date)
    weather_df["date"] = _normalize_date_column(weather_df, resolved_date)

    merged_df = (
        pd.merge(
            prices_df,
            weather_df,
            on=["date", "region"],
            how="inner",
            suffixes=("_price", "_weather"),
        )
        .sort_values(["date", "region"])
        .reset_index(drop=True)
    )

    if merged_df.empty:
        raise ValueError(
            f"Ingen matchande data efter sammanslagning av elpriser och väder för {date_str}."
        )

    gold_dir.mkdir(parents=True, exist_ok=True)
    json_path = gold_dir / f"combined_{date_str}_gold.json"
    parquet_path = gold_dir / f"combined_{date_str}_gold.parquet"

    json_df = merged_df.copy()
    json_df["date"] = json_df["date"].apply(
        lambda d: d.isoformat() if hasattr(d, "isoformat") else str(d)
    )
    records = json_df.where(pd.notna(json_df), None).to_dict(orient="records")

    parquet_df = merged_df.copy()
    parquet_df["date"] = pd.to_datetime(parquet_df["date"])

    gold_payload = {
        "source": "elpriser + open-meteo",
        "layer": "gold",
        "date": date_str,
        "region_count": len(records),
        "records": records,
    }

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(
            gold_payload,
            f,
            ensure_ascii=False,
            indent=2,
            default=_json_default,
        )

    parquet_df.to_parquet(parquet_path, index=False)

    return json_path, parquet_path


def main() -> None:
    args = parse_args()
    target_date = parse_target_date(args.date)
    json_path, parquet_path = build_gold_combined_for_date(target_date)
    print(f"Klar! Sparade sammanslagen Gold-data till {json_path} och {parquet_path}.")


if __name__ == "__main__":
    main()