# Swedish Energy & Weather Data Pipeline

An end-to-end **Medallion Architecture** data pipeline built with **Python** and orchestrated by **Apache Airflow**. The pipeline ingests daily Swedish electricity spot prices (SE1–SE4) and regional weather observations, normalizes and enriches the datasets across Bronze (Raw), Silver, and Gold layers, and outputs analytics-ready **JSON** and **Parquet** files.

---

## Architecture Overview

The pipeline follows a daily batch workflow orchestrated via Airflow's TaskFlow API (`@task`):

1. **Bronze (`data/raw/`)** – Parallel ingestion of raw electricity spot prices (`SE1`–`SE4`) and weather observations from external APIs.
2. **Silver (`data/silver/`)** – Schema standardization, timestamp normalization, data cleaning, and type casting using `pandas`.
3. **Gold (`data/gold/`)** – Aggregated daily metrics per bidding zone (`elpriser_*_gold`, `weather_*_gold`) and a unified analytical dataset (`combined_*_gold`) exported as both `.json` and `.parquet`.

### Airflow DAG Execution

![Airflow Pipeline Success](docs/airflow_pipeline_success.png)

---

## Tech Stack

* **Orchestration:** Apache Airflow (TaskFlow API)
* **Language:** Python 3.14
* **Data Processing & Storage:** Pandas, PyArrow (Parquet & JSON)
* **HTTP Client:** Requests, `urllib`
* **Environment:** Linux (WSL2)

---

## Project Structure

```text
se-energy-weather-pipeline/
├── dags/
│   └── se_energy_weather_dag.py      # Airflow DAG definition (daily schedule at 06:00 UTC)
├── data/
│   ├── raw/                          # Bronze layer (gitignored, preserved via .gitkeep)
│   ├── silver/                       # Silver layer (gitignored, preserved via .gitkeep)
│   └── gold/                         # Gold layer (gitignored, preserved via .gitkeep)
├── docs/
│   └── airflow_pipeline_success.png  # Airflow Graph view of a successful DAG run
├── examples/                         # Sample Gold layer outputs for quick inspection
├── src/
│   ├── extract/
│   │   ├── fetch_prices.py           # Fetches hourly spot prices for SE1–SE4
│   │   ├── fetch_weather.py          # Fetches weather data per Swedish price zone
│   │   └── weather_locations.py      # Representative coordinates for SE1–SE4
│   ├── transform/
│   │   ├── transform_prices.py       # Cleans and normalizes raw price data (Silver)
│   │   └── transform_weather.py      # Cleans and normalizes raw weather data (Silver)
│   └── gold/
│       ├── build_gold_prices.py      # Builds daily price metrics per bidding zone
│       ├── build_gold_weather.py     # Builds daily weather summaries per zone
│       └── build_gold_combined.py    # Joins Gold price and weather datasets
├── .gitignore
├── README.md
└── requirements.txt
```

---

## Getting Started

### 1. Clone the Repository

```bash
git clone [https://github.com/sameribrahim911-cell/se-energy-weather-pipeline.git](https://github.com/sameribrahim911-cell/se-energy-weather-pipeline.git)
cd se-energy-weather-pipeline
```

### 2. Set Up a Virtual Environment & Install Dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Run Pipeline Steps Manually (CLI)

Each module under `src/` can be executed standalone for a target date (`YYYY-MM-DD`), for example:

```bash
# 1. Extract (Bronze)
python -m src.extract.fetch_prices --date 2026-12-08
python -m src.extract.fetch_weather --date 2026-12-08

# 2. Transform (Silver)
python -m src.transform.transform_prices --date 2026-12-08
python -m src.transform.transform_weather --date 2026-12-08

# 3. Aggregate & Join (Gold)
python -m src.gold.build_gold_prices --date 2026-12-08
python -m src.gold.build_gold_weather --date 2026-12-08
python -m src.gold.build_gold_combined --date 2026-12-08
```

### 4. Run via Apache Airflow

1. Ensure `dags/se_energy_weather_dag.py` is linked or copied into your `AIRFLOW_HOME/dags` directory.
2. Start Airflow (`airflow standalone`) and open the UI at `http://localhost:8080`.
3. Enable and trigger the `se_energy_weather_pipeline` DAG.


## Sample Output

Sample Gold-layer files are available in the `examples/` directory so you can inspect the output schema without running the pipeline first.


## Future Improvements

- Add automated unit and data-quality tests with `pytest`
- Containerize the pipeline and Airflow setup with Docker Compose
- Load Gold Parquet tables into a cloud data warehouse (e.g., DuckDB, Snowflake, or BigQuery)
