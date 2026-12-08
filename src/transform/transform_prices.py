from __future__ import annotations

import argparse
from datetime import date
import json
import logging
from pathlib import Path

import pandas as pd

# Global standardkonfiguration för svenska elområden som pipelinen bearbetar.
REGIONS = ["SE1", "SE2", "SE3", "SE4"]
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_SILVER_DIR = PROJECT_ROOT / "data" / "silver"

logger = logging.getLogger(__name__)


def setup_logging() -> None:
    # Konfigurerar rotloggern så att info- och varningsmeddelanden skrivs med tidsstämpel.
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def _normalize_target_date_str(target_date: date | str | None = None) -> str:
    if target_date is None:
        return date.today().isoformat()
    if isinstance(target_date, date):
        return target_date.isoformat()
    return date.fromisoformat(target_date).isoformat()


def parse_args() -> argparse.Namespace:
    # Läser CLI-argument; dest="target_date" gör värdet åtkomligt som args.target_date (str).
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


def load_bronze_rows(
    date_str: str,
    regions: list[str],
    raw_dir: Path | None = None,
) -> list[dict]:
    # Läser rådata lokalt från data/raw/ (inga nya API-anrop görs i Silver-lagret).
    bronze_dir = raw_dir if raw_dir is not None else DEFAULT_RAW_DIR
    silver_rows: list[dict] = []

    # Använder parametern `regions` (små bokstäver) så funktionen är återanvändbar och testbar.
    for region in regions:
        input_path = bronze_dir / f"elpriser_{date_str}_{region}.json"

        # Hoppa över saknade elområden med en varning i stället för att krascha hela körningen.
        if not input_path.exists():
            logger.warning("%s - Hittade ingen rådatafil: %s", region, input_path)
            continue

        raw_data = json.loads(input_path.read_text(encoding="utf-8"))
        logger.info("%s - Läste %d poster från %s", region, len(raw_data), input_path)

        # Mappar API:ets blandade nycklar till enhetlig snake_case och lägger till region.
        # .get(...) undviker KeyError om en nyckel saknas i en enskild post.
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
    # Gör om listan av dictionaries till en DataFrame och typkonverterar fälten.
    df = pd.DataFrame(silver_rows)

    df["region"] = df["region"].astype("string")
    df["time_start"] = pd.to_datetime(df["time_start"], errors="coerce")
    df["time_end"] = pd.to_datetime(df["time_end"], errors="coerce")

    for col in ("sek_per_kwh", "eur_per_kwh", "exr"):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("float64")

    # Härledda kolumner som underlättar filtrering och aggregering i nästa lager.
    df["date"] = df["time_start"].dt.strftime("%Y-%m-%d")
    df["hour"] = df["time_start"].dt.hour.astype("int32")

    # Loggar datatyper, saknade värden och eventuella dubbletter för kvalitetssäkring.
    logger.info("Datatyper i Silver:\n%s", df.dtypes)

    missing_counts = df.isna().sum()
    logger.info("Saknade värden per kolumn:\n%s", missing_counts)

    duplicate_count = int(df.duplicated(subset=["region", "time_start"]).sum())
    logger.info("Antal dubbletter (region, time_start): %d", duplicate_count)

    return df


def save_silver_outputs(
    df: pd.DataFrame,
    date_str: str,
    silver_dir: Path | None = None,
) -> dict[str, Path]:
    output_dir = silver_dir if silver_dir is not None else DEFAULT_SILVER_DIR
    # Skapar katalogen om den inte finns; parents=True hanterar även saknade föräldramappar.
    output_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: dict[str, Path] = {}

    # 1. Spara JSON (lättläst format för inspektion och felsökning).
    # Kopierar df så tidsstämpel-formateringen nedan inte ändrar original-DataFrame:n.
    df_to_save = df.copy()
    df_to_save["time_start"] = df_to_save["time_start"].dt.strftime("%Y-%m-%dT%H:%M:%S%z")
    df_to_save["time_end"] = df_to_save["time_end"].dt.strftime("%Y-%m-%dT%H:%M:%S%z")
    cleaned_rows = df_to_save.to_dict(orient="records")

    json_path = output_dir / f"elpriser_{date_str}_silver.json"
    json_path.write_text(
        json.dumps(cleaned_rows, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("Sparade Silver-JSON till: %s", json_path)
    saved_paths["json"] = json_path

    # 2. Spara Parquet (komprimerat binärformat som bevarar datetime64, float64 och int32).
    parquet_path = output_dir / f"elpriser_{date_str}_silver.parquet"
    try:
        # index=False undviker att pandas interna radindex sparas som en extra kolumn.
        df.to_parquet(parquet_path, index=False)
        logger.info("Sparade Silver-Parquet till: %s", parquet_path)
        saved_paths["parquet"] = parquet_path
    except ImportError:
        logger.warning(
            "Kunde inte spara %s eftersom inget Parquet-bibliotek (t.ex. pyarrow) är installerat i .venv.",
            parquet_path,
        )

    return saved_paths


def transform_prices_for_date(
    target_date: date | str | None = None,
    regions: list[str] | None = None,
    raw_dir: Path | None = None,
    silver_dir: Path | None = None,
) -> dict[str, Path]:
    date_str = _normalize_target_date_str(target_date)
    active_regions = regions if regions is not None else REGIONS

    logger.info("Startar Silver-transformation för datum: %s", date_str)
    silver_rows = load_bronze_rows(date_str, active_regions, raw_dir=raw_dir)
    logger.info("Totalt förberedda Silver-rader: %d", len(silver_rows))

    if not silver_rows:
        raise FileNotFoundError(
            f"Ingen rådata hittades för {date_str} i {raw_dir or DEFAULT_RAW_DIR}."
        )

    df = transform_and_validate(silver_rows)
    return save_silver_outputs(df, date_str, silver_dir=silver_dir)


def main() -> None:
    # Samordnar hela Silver-flödet från inläsning till sparande.
    setup_logging()
    args = parse_args()
    transform_prices_for_date(args.target_date)


# Kör bara main() när filen exekveras direkt, inte när den importeras som en modul.
if __name__ == "__main__":
    main()