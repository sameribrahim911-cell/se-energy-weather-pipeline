from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow.sdk import dag, task

# Pekar ut projektets rotmapp i WSL2 så att src/ kan importeras och PROJECT_ROOT fungerar
PROJECT_ROOT = Path("/mnt/c/Users/Samer.ibrahim1/se-energy-weather-pipeline")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@dag(
    dag_id="se_energy_weather_pipeline",
    description="Daglig Medallion-pipeline (Extract -> Transform -> Gold) för svenska elpriser och väderdata",
    schedule="0 6 * * *",  # Körs varje dag kl. 06:00 UTC
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "samer",
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
    },
    tags=["medallion", "energy", "weather"],
)
def se_energy_weather_pipeline():

    # --- EXTRACT ---
    @task()
    def fetch_prices(run_date: str) -> str:
        from src.extract.fetch_prices import fetch_prices_for_date
        fetch_prices_for_date(run_date)
        return run_date

    @task()
    def fetch_weather(run_date: str) -> str:
        from src.extract.fetch_weather import fetch_weather_for_date
        fetch_weather_for_date(run_date)
        return run_date

    # --- TRANSFORM ---
    @task()
    def transform_prices(run_date: str) -> str:
        from src.transform.transform_prices import transform_prices_for_date
        transform_prices_for_date(run_date)
        return run_date

    @task()
    def transform_weather(run_date: str) -> str:
        from src.transform.transform_weather import transform_weather_for_date
        transform_weather_for_date(run_date)
        return run_date

    # --- GOLD ---
    @task()
    def build_gold_prices(run_date: str) -> str:
        from src.gold.build_gold_prices import build_gold_prices_for_date
        build_gold_prices_for_date(run_date)
        return run_date

    @task()
    def build_gold_weather(run_date: str) -> str:
        from src.gold.build_gold_weather import build_gold_weather_for_date
        build_gold_weather_for_date(run_date)
        return run_date

    @task()
    def build_gold_combined(prices_date: str, weather_date: str) -> str:
        from src.gold.build_gold_combined import build_gold_combined_for_date
        build_gold_combined_for_date(prices_date)
        return prices_date

    # --- BEROENDEN (DAG-flödet) ---
    # "{{ ds }}" är Airflows inbyggda körningsdatum i formatet YYYY-MM-DD
    raw_prices = fetch_prices("{{ ds }}")
    raw_weather = fetch_weather("{{ ds }}")

    silver_prices = transform_prices(raw_prices)
    silver_weather = transform_weather(raw_weather)

    gold_prices = build_gold_prices(silver_prices)
    gold_weather = build_gold_weather(silver_weather)

    build_gold_combined(gold_prices, gold_weather)


se_energy_weather_pipeline()