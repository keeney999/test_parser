import requests

url = "https://boards.by/local/ajax/map.php"
params = {"action": "getObjects", "city": "Минск"}
headers = {"User-Agent": "Mozilla/5.0", "X-Requested-With": "XMLHttpRequest"}

resp = requests.get(url, params=params, headers=headers)
print("Status:", resp.status_code)
print("Content type:", resp.headers.get("content-type"))
print("First 500 chars:", resp.text[:500])
