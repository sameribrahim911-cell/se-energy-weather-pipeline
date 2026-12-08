from __future__ import annotations

import argparse
import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

try:
    from src.extract.weather_locations import REFERENCE_CITIES, WeatherCity
except ModuleNotFoundError:
    from weather_locations import REFERENCE_CITIES, WeatherCity

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"

HOURLY_VARIABLES = [
    "temperature_2m",
    "wind_speed_10m",
    "shortwave_radiation",
]

logger = logging.getLogger(__name__)


def _normalize_target_date(target_date: date | str | None = None) -> date:
    if target_date is None:
        return date.today()
    if isinstance(target_date, date):
        return target_date
    return date.fromisoformat(target_date)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Hämta rå väderdata från Open-Meteo till Bronze-lagret."
    )
    parser.add_argument(
        "--date",
        type=str,
        default=date.today().isoformat(),
        help="Datum i formatet YYYY-MM-DD (standard: dagens datum).",
    )
    return parser.parse_args()


def choose_endpoint(target_date: date) -> str:
    # Open-Meteos arkiv-API används för äldre datum, medan standard-API:et täcker aktuella/nära dagar.
    if target_date < (date.today() - timedelta(days=5)):
        return "https://archive-api.open-meteo.com/v1/archive"
    return "https://api.open-meteo.com/v1/forecast"


def fetch_city_weather(city: WeatherCity, target_date: date) -> dict:
    base_url = choose_endpoint(target_date)
    params = {
        "latitude": city.latitude,
        "longitude": city.longitude,
        "hourly": ",".join(HOURLY_VARIABLES),
        "start_date": target_date.isoformat(),
        "end_date": target_date.isoformat(),
        "timezone": "Europe/Stockholm",
    }
    url = f"{base_url}?{urlencode(params)}"

    try:
        with urlopen(url, timeout=15) as response:
            raw_text = response.read().decode("utf-8")
            payload = json.loads(raw_text)
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(
            f"Nätverks- eller API-fel vid hämtning för {city.name} ({city.region}): {exc}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Ogiltigt JSON-svar från Open-Meteo för {city.name} ({city.region}): {exc}"
        ) from exc

    return {
        "source": "open-meteo",
        "endpoint": base_url,
        "fetched_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "requested_date": target_date.isoformat(),
        "city": city.name,
        "region": city.region,
        "latitude": city.latitude,
        "longitude": city.longitude,
        "raw_response": payload,
    }


def save_bronze_json(
    data: dict,
    target_date: date,
    city: WeatherCity,
    output_dir: Path | None = None,
) -> Path:
    raw_dir = output_dir if output_dir is not None else RAW_DIR
    raw_dir.mkdir(parents=True, exist_ok=True)
    city_slug = city.name.lower()
    output_path = raw_dir / f"weather_{target_date.isoformat()}_{city.region}_{city_slug}.json"
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return output_path


def fetch_weather_for_date(
    target_date: date | str | None = None,
    output_dir: Path | None = None,
) -> list[Path]:
    resolved_date = _normalize_target_date(target_date)
    raw_dir = output_dir if output_dir is not None else RAW_DIR

    saved_files: list[Path] = []
    for city in REFERENCE_CITIES:
        record = fetch_city_weather(city, resolved_date)
        out_file = save_bronze_json(record, resolved_date, city, output_dir=raw_dir)
        logger.info("Sparade Bronze-fil: %s", out_file)
        saved_files.append(out_file)

    logger.info(
        "Klart! Sparade %d väderfiler i %s för datum %s.",
        len(saved_files),
        raw_dir,
        resolved_date.isoformat(),
    )
    return saved_files


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    args = parse_args()
    fetch_weather_for_date(args.date)


if __name__ == "__main__":
    main()