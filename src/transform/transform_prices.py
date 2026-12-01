import argparse
from datetime import date
import json
import logging
from pathlib import Path
import pandas as pd

REGIONS = ["SE1", "SE2", "SE3", "SE4"]
CRITICAL_COLUMNS = ["region", "time_start", "sek_per_kwh"]


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Transform Bronze electricity price JSON files into Silver datasets."
    )
    parser.add_argument(
        "--date",
        dest="target_date",
        default=date.today().isoformat(),
        help="Target date in YYYY-MM-DD format (defaults to today).",
    )
    return parser.parse_args()


def load_bronze_rows(date_str: str, regions: list[str]) -> list[dict]:
    silver_rows: list[dict] = []

    for region in regions:
        input_path = Path(f"data/raw/elpriser_{date_str}_{region}.json")

        if not input_path.exists():
            logging.warning("%s - Hittade ingen rådatafil: %s", region, input_path)
            continue

        raw_data = json.loads(input_path.read_text(encoding="utf-8"))
        logging.info("%s - Läste %d poster från %s", region, len(raw_data), input_path)

        for row in raw_data:
            silver_rows.append(
                {
                    "region": region,
                    "time_start": row.get("time_start"),
                    "time_end": row.get("time_end"),
                    "sek_per_kwh": row.get("SEK_per_kWh"),
                    "eur_per_kwh": row.get("EUR_per_kWh"),
                    "exr": row.get("EXR"),
                }
            )

    return silver_rows


def transform_and_validate(silver_rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(silver_rows)
    if df.empty:
        return df

    df["time_start"] = pd.to_datetime(df["time_start"], errors="coerce")
    df["time_end"] = pd.to_datetime(df["time_end"], errors="coerce")

    for col in ["sek_per_kwh", "eur_per_kwh", "exr"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Rensa rader som saknar kritiska fält
    missing_critical_mask = df[CRITICAL_COLUMNS].isna().any(axis=1)
    invalid_count = int(missing_critical_mask.sum())
    if invalid_count > 0:
        logging.warning(
            "Hittade %d rader med saknade kritiska värden (%s) – rensar bort dem.",
            invalid_count,
            ", ".join(CRITICAL_COLUMNS),
        )
        df = df.loc[~missing_critical_mask].copy()

    # Anrika med härledda tidsfält och sortera konsekvent
    df["date"] = df["time_start"].dt.strftime("%Y-%m-%d")
    df["hour"] = df["time_start"].dt.hour
    df = df.sort_values(["region", "time_start"]).reset_index(drop=True)

    logging.info("Datatyper:\n%s", df.dtypes.to_string())
    logging.info("Saknade värden per kolumn:\n%s", df.isna().sum().to_string())

    duplicate_count = int(df.duplicated(subset=["region", "time_start"]).sum())
    logging.info("Antal dubbletter (region, time_start): %d", duplicate_count)

    if duplicate_count > 0:
        df = df.drop_duplicates(subset=["region", "time_start"]).reset_index(drop=True)
        logging.info(
            "Rensade bort %d dubbletter. Kvarvarande rader: %d",
            duplicate_count,
            len(df),
        )

    return df


def save_silver_outputs(df: pd.DataFrame, date_str: str) -> None:
    silver_dir = Path("data/silver")
    silver_dir.mkdir(parents=True, exist_ok=True)

    # 1. Spara JSON (lättläst format för inspektion)
    df_to_save = df.copy()
    df_to_save["time_start"] = df_to_save["time_start"].dt.strftime("%Y-%m-%dT%H:%M:%S%z")
    df_to_save["time_end"] = df_to_save["time_end"].dt.strftime("%Y-%m-%dT%H:%M:%S%z")
    cleaned_rows = df_to_save.to_dict(orient="records")

    json_path = silver_dir / f"elpriser_{date_str}_silver.json"
    json_path.write_text(json.dumps(cleaned_rows, indent=2, ensure_ascii=False), encoding="utf-8")
    logging.info("Sparade Silver-JSON till: %s", json_path)

    # 2. Spara Parquet (bevarar datetime64 och float64 direkt)
    parquet_path = silver_dir / f"elpriser_{date_str}_silver.parquet"
    try:
        df.to_parquet(parquet_path, index=False)
        logging.info("Sparade Silver-Parquet till: %s", parquet_path)
    except ImportError:
        logging.warning(
            "Kunde inte spara %s eftersom inget Parquet-bibliotek (t.ex. pyarrow) är installerat i .venv.",
            parquet_path,
        )


def main() -> None:
    setup_logging()
    args = parse_args()

    logging.info("Startar Silver-transformation för datum: %s", args.target_date)
    silver_rows = load_bronze_rows(args.target_date, REGIONS)
    logging.info("Totalt förberedda Silver-rader: %d", len(silver_rows))

    if not silver_rows:
        logging.warning("Ingen rådata hittades för %s. Avslutar utan utdata.", args.target_date)
        return

    df = transform_and_validate(silver_rows)
    save_silver_outputs(df, args.target_date)


if __name__ == "__main__":
    main()