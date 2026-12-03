# SE Energy & Weather Pipeline

En datapipeline byggd enligt **Medallion-arkitekturen** (Bronze, Silver, Gold) i Python för att hämta, strukturera och analysera svenska elpriser per elområde (`SE1`–`SE4`), med förberedelse för att koppla på väderdata i kommande steg.

---

## Arkitektur

Pipelinen bearbetar data stegvis i tre tydliga lager:

| Lager | Mapp | Format | Beskrivning |
| :--- | :--- | :--- | :--- |
| **Bronze (Raw)** | `data/raw/` | `.json` | Rådata per datum och elområde (`SE1`–`SE4`) direkt från datakällan. |
| **Silver (Cleaned)** | `data/silver/` | `.parquet`, `.json` | Rensad, normaliserad och typsäkrad data (`datetime64`, `float64`, `int32`) med validering och härledda tidsfält. |
| **Gold (Aggregated)** | `data/gold/` | `.parquet`, `.json` | Dagliga nyckeltal i SEK/kWh per elområde: snitt-, min- och maxpris, prisspridning, standardavvikelse samt billigaste och dyraste 15-minuterskvart. |

---

## Projektstruktur

```text
se-energy-weather-pipeline/
├── data/
│   ├── raw/                        # Bronze: rådatafiler (elpriser_YYYY-MM-DD_SEX.json)
│   ├── silver/                     # Silver: städad data (elpriser_YYYY-MM-DD_silver.parquet/.json)
│   └── gold/                       # Gold: aggregerade nyckeltal (elpriser_YYYY-MM-DD_gold.parquet/.json)
├── src/
│   ├── extract/
│   │   └── test_api.py             # Hämtar rådata till Bronze-lagret
│   ├── transform/
│   │   └── transform_prices.py     # Transformerar och validerar Bronze -> Silver
│   └── gold/
│       └── build_gold_prices.py    # Aggregerar Silver -> Gold
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Körning

Starta skripten från projektroten med önskat datum via `--date` (`YYYY-MM-DD`). Till exempel:

```powershell
python src/extract/test_api.py --date 2026-12-02
python src/transform/transform_prices.py --date 2026-12-02
python src/gold/build_gold_prices.py --date 2026-12-02