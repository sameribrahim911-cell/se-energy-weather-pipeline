from datetime import date
import json
from pathlib import Path
import pandas as pd

# 1. Förbered dagens datum och elområden
today = date.today()
date_str = today.strftime("%Y-%m-%d")
regions = ["SE1", "SE2", "SE3", "SE4"]

# Samlar rensade poster från alla elområden inför Silver-lagret
silver_rows = []

# 2. Läs in rådata från Bronze-lagret (data/raw) och strukturera fälten
for region in regions:
    input_path = Path(f"data/raw/elpriser_{date_str}_{region}.json")

    if not input_path.exists():
        print(f"{region} - Hittade ingen rådatafil: {input_path}")
        continue

    raw_data = json.loads(input_path.read_text(encoding="utf-8"))
    print(f"{region} - Läste {len(raw_data)} poster från {input_path}")

    for row in raw_data:
        silver_rows.append({
            "region": region,
            "time_start": row.get("time_start"),
            "time_end": row.get("time_end"),
            "sek_per_kwh": row.get("SEK_per_kWh"),
            "eur_per_kwh": row.get("EUR_per_kWh"),
            "exr": row.get("EXR"),
        })

print(f"Totalt förberedda Silver-rader: {len(silver_rows)}")

# 3. Skapa DataFrame, omvandla tidsstämplar, kontrollera dtypes och rensa dubbletter
df = pd.DataFrame(silver_rows)
df["time_start"] = pd.to_datetime(df["time_start"], errors="coerce")
df["time_end"] = pd.to_datetime(df["time_end"], errors="coerce")

print("\n--- Första raderna ---")
print(df.head(5))

print("\n--- Datatyper (dtypes) ---")
print(df.dtypes)

duplicate_count = int(df.duplicated(subset=["region", "time_start"]).sum())
print(f"\nAntal dubbletter (region, time_start): {duplicate_count}")

if duplicate_count > 0:
    df = df.drop_duplicates(subset=["region", "time_start"]).reset_index(drop=True)
    print(f"Rensade bort {duplicate_count} dubbletter. Kvarvarande rader: {len(df)}")

# 4. Spara den rensade datan i Silver-lagret (data/silver)
df_to_save = df.copy()
df_to_save["time_start"] = df_to_save["time_start"].dt.strftime("%Y-%m-%dT%H:%M:%S%z")
df_to_save["time_end"] = df_to_save["time_end"].dt.strftime("%Y-%m-%dT%H:%M:%S%z")
cleaned_rows = df_to_save.to_dict(orient="records")

silver_path = Path(f"data/silver/elpriser_{date_str}_silver.json")
silver_path.parent.mkdir(parents=True, exist_ok=True)
silver_path.write_text(json.dumps(cleaned_rows, indent=2, ensure_ascii=False), encoding="utf-8")

print(f"\nSparade Silver-data till: {silver_path}")