import requests

url = "https://www.elprisetjustnu.se/api/v1/prices/2026/12-01_SE3.json"
response = requests.get(url)

print("Statuskod:", response.status_code)

data = response.json()
print("Antal poster:", len(data))
print("Första posten:", data[0])