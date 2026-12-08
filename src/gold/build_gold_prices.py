from __future__ import annotations

import argparse
from datetime import date
import json
import logging
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SILVER_DIR = PROJECT_ROOT / "data" / "silver"
DEFAULT_GOLD_DIR = PROJECT_ROOT / "data" / "gold"

logger = logging.getLogger(__name__)


def setup_logging() -> None:
    # Konfigurerar rotloggern så att alla moduler får samma format med tidsstämpel och nivå.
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
    # Skapar CLI-tolk så skriptet kan köras med valfritt datum eller falla tillbaka på dagens datum.
    parser = argparse.ArgumentParser(
        description="Aggregate Silver electricity price Parquet into Gold daily SEK metrics."
    )
    # dest="target_date" gör att vi kommer åt värdet som args.target_date (str) i main().
    parser.add_argument(
        "--date",
        dest="target_date",
        default=date.today().isoformat(),
        help="Target date in YYYY-MM-DD format (defaults to today).",
    )
    return parser.parse_args()


def load_silver_parquet(
    date_str: str,
    silver_dir: Path | None = None,
) -> pd.DataFrame:
    # Bygger sökvägen till Silver-Parquet för det angivna datumet.
    source_dir = silver_dir if silver_dir is not None else DEFAULT_SILVER_DIR
    input_path = source_dir / f"elpriser_{date_str}_silver.parquet"

    if not input_path.exists():
        raise FileNotFoundError(f"Hittade ingen Silver-Parquet-fil: {input_path}")

    # Läser Parquet som bevarar datatyper (datetime64, float64, int32) utan omvandlingsstrul.
    df = pd.read_parquet(input_path)
    logger.info("Läste %d rader från %s", len(df), input_path)
    return df


def build_daily_gold(df: pd.DataFrame) -> pd.DataFrame:
    # Arbetar på en kopia så att indata-DataFrame:n inte muteras oväntat.
    work_df = df.copy()

    # Säkerställer att time_start är datetime och rensar bort rader som saknar nyckelfält.
    work_df["time_start"] = pd.to_datetime(work_df["time_start"], errors="coerce")
    work_df = work_df.dropna(subset=["date", "region", "time_start", "sek_per_kwh"])

    # Sorterar kronologiskt per dag och region så att idx min/max vid likaläge blir deterministiskt.
    work_df = work_df.sort_values(["date", "region", "time_start"])

    # Formaterar starttiden som HH:MM (t.ex. "02:15") för att enkelt visa vilken kvart som gäller.
    work_df["quarter_start"] = work_df["time_start"].dt.strftime("%H:%M")

    gold_rows: list[dict] = []

    # Grupperar per dag och elområde (SE1-SE4) för att ta fram en sammanfattningsrad per grupp.
    for (day_str, region), group in work_df.groupby(["date", "region"], sort=True):
        sek = group["sek_per_kwh"]

        # Hämtar index för lägsta respektive högsta SEK-pris under dygnet för den aktuella regionen.
        min_idx = sek.idxmin()
        max_idx = sek.idxmax()

        # Plockar ut motsvarande rader för att kunna läsa ut vilken kvart priset inträffade på.
        cheapest_row = group.loc[min_idx]
        expensive_row = group.loc[max_idx]

        # Omvandlar till vanliga Python-floats innan avrundning och serialisering.
        min_sek = float(sek.loc[min_idx])
        max_sek = float(sek.loc[max_idx])

        # Bygger raden med SEK-prisnivåer, spridning/volatilitet och billigaste/dyraste 15-minuterskvart.
        row_dict: dict = {
            "date": day_str,
            "region": str(region),
            "observations": int(len(group)),
            "avg_sek_per_kwh": round(float(sek.mean()), 4),
            "min_sek_per_kwh": round(min_sek, 4),
            "max_sek_per_kwh": round(max_sek, 4),
            # Prisspridning (max - min) visar hur mycket priset rört sig mellan lägsta och högsta kvart.
            "spread_sek_per_kwh": round(max_sek - min_sek, 4),
            # ddof=0 ger populationsstandardavvikelse över dygnets observationer.
            "std_sek_per_kwh": round(float(sek.std(ddof=0)), 4),
            "cheapest_quarter": str(cheapest_row["quarter_start"]),
            "cheapest_quarter_sek": round(min_sek, 4),
            "most_expensive_quarter": str(expensive_row["quarter_start"]),
            "most_expensive_quarter_sek": round(max_sek, 4),
        }

        gold_rows.append(row_dict)

    gold_df = pd.DataFrame(gold_rows)
    logger.info("Byggde %d Gold-rader (per datum och elområde).", len(gold_df))
    return gold_df


def save_gold_outputs(
    gold_df: pd.DataFrame,
    date_str: str,
    gold_dir: Path | None = None,
) -> dict[str, Path]:
    # Skapar data/gold om mappen inte redan finns; parents=True skapar även mellanliggande mappar.
    output_dir = gold_dir if gold_dir is not None else DEFAULT_GOLD_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: dict[str, Path] = {}

    # 1. Sparar JSON med indentering och UTF-8 så resultatet är lätt att inspektera manuellt.
    json_path = output_dir / f"elpriser_{date_str}_gold.json"
    json_path.write_text(
        json.dumps(gold_df.to_dict(orient="records"), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("Sparade Gold-JSON till: %s", json_path)
    saved_paths["json"] = json_path

    # 2. Sparar Parquet som primärt analysformat utan pandas interna indexkolumn.
    parquet_path = output_dir / f"elpriser_{date_str}_gold.parquet"
    try:
        gold_df.to_parquet(parquet_path, index=False)
        logger.info("Sparade Gold-Parquet till: %s", parquet_path)
        saved_paths["parquet"] = parquet_path
    except ImportError:
        # Loggar en varning i stället för att krascha ifall ett Parquet-paket saknas i miljön.
        logger.warning(
            "Kunde inte spara %s eftersom inget Parquet-bibliotek (t.ex. pyarrow) är installerat.",
            parquet_path,
        )

    return saved_paths


def build_gold_prices_for_date(
    target_date: date | str | None = None,
    silver_dir: Path | None = None,
    gold_dir: Path | None = None,
) -> dict[str, Path]:
    date_str = _normalize_target_date_str(target_date)
    logger.info("Startar Gold-aggregering för datum: %s", date_str)

    # Steg 1: Läs in Silver-Parquet för valt datum.
    silver_df = load_silver_parquet(date_str, silver_dir=silver_dir)
    if silver_df.empty:
        raise ValueError(f"Silver-data är tom för datum {date_str}.")

    # Steg 2: Beräkna dagliga SEK-nyckeltal och billigaste/dyraste kvart per elområde.
    gold_df = build_daily_gold(silver_df)
    if gold_df.empty:
        raise ValueError(f"Inga giltiga rader kvar efter filtrering för {date_str}.")

    # Steg 3: Spara Gold-utdata i både JSON och Parquet.
    return save_gold_outputs(gold_df, date_str, gold_dir=gold_dir)


def main() -> None:
    # Startar loggning och tolkar kommandoradsargument (framför allt --date).
    setup_logging()
    args = parse_args()
    build_gold_prices_for_date(args.target_date)


# Kör bara main() när skriptet startas direkt, inte när det importeras av ett annat skript/test.
if __name__ == "__main__":
    main()