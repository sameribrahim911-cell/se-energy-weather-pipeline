# SE Energy & Weather Pipeline

En datapipeline byggd enligt **Medallion-arkitekturen** (Bronze, Silver, Gold) i Python med `pandas` för att hämta, rensa, aggregera och koppla samman svenska elpriser per elområde (`SE1`–`SE4`) och väderdata.

---

## Arkitektur

Pipelinen bearbetar elpris- och väderdata stegvis i tre lager och slår sedan ihop dem i Gold-lagret:

| Lager | Mapp | Format | Beskrivning |
| :--- | :--- | :--- | :--- |
| **Bronze (Raw)** | `data/raw/` | `.json` | Rådata per datum och elområde (`SE1`–`SE4`) samt väderdata från respektive datakälla. |
| **Silver (Cleaned)** | `data/silver/` | `.parquet`, `.json` | Rensad, normaliserad och typsäkrad data (`pandas`) med validering och härledda fält för både elpriser och väder. |
| **Gold (Aggregated)** | `data/gold/` | `.parquet`, `.json` | Dagliga nyckeltal per elområde (`SE1`–`SE4`) för elpriser (SEK/kWh, spridning, kvartar), väder samt sammanslagen tabell (`combined_YYYY-MM-DD_gold.*`). |

---

## Projektstruktur

```text
se-energy-weather-pipeline/
├── data/
│   ├── raw/                        # Bronze: rådata för elpriser och väder
│   ├── silver/                     # Silver: städad data (.parquet och .json)
│   └── gold/                       # Gold: aggregerad & sammanslagen data (.parquet och .json)
├── src/
│   ├── extract/
│   │   ├── test_api.py             # Hämtar rå elprisdata till Bronze
│   │   ├── fetch_weather.py        # Hämtar rå väderdata till Bronze
│   │   └── weather_locations.py    # Definitioner av mätplatser/städer per elområde
│   ├── transform/
│   │   ├── transform_prices.py     # Transformerar och validerar elpriser (Bronze -> Silver)
│   │   └── transform_weather.py    # Transformerar och validerar väderdata (Bronze -> Silver)
│   └── gold/
│       ├── __init__.py
│       ├── build_gold_prices.py    # Aggregerar elpriser per elområde (Silver -> Gold)
│       ├── build_gold_weather.py   # Aggregerar väderdata per elområde (Silver -> Gold)
│       └── build_gold_combined.py  # Slår ihop Gold-elpriser och Gold-väder på date & region
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Körning

Starta skripten från projektroten med önskat datum via `--date` (`YYYY-MM-DD`). Till exempel:

```powershell
# 1. Hämta rådata (Bronze)
python src/extract/test_api.py --date 2026-12-07
python src/extract/fetch_weather.py --date 2026-12-07

# 2. Transformera till Silver
python src/transform/transform_prices.py --date 2026-12-07
python src/transform/transform_weather.py --date 2026-12-07

# 3. Bygg Gold-lager och slå ihop elpriser + väder
python src/gold/build_gold_prices.py --date 2026-12-07
python src/gold/build_gold_weather.py --date 2026-12-07
python src/gold/build_gold_combined.py --date 2026-12-07
```
