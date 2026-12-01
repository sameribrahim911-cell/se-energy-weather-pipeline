import json
from pathlib import Path
import requests
from datetime import date

today = date.today()
year = today.strftime("%Y")
month_day = today.strftime("%m-%d")
date_str = today.strftime("%Y-%m-%d")
regions = ["SE1", "SE2", "SE3", "SE4"]

for region in regions:
    # 1. Hämta elprisdata från API:et för valt elområde
    url = f"https://www.elprisetjustnu.se/api/v1/prices/{year}/{month_day}_{region}.json"
    response = requests.get(url)
    print(f"{region} - Statuskod:", response.status_code)

    # 2. Omvandla JSON-svaret till en Python-lista
    data = response.json()

    # 3. Spara oförändrad rådata i Bronze-lagret (data/raw)
    output_path = Path(f"data/raw/elpriser_{date_str}_{region}.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{region} - Sparade rådata till:", output_path)
    if response.status_code != 200:
        print(f"{region} - Misslyckades att hämta data, hoppar över.")
        continue