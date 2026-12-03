# scripts/list_leagues.py - v2: print ALL England leagues + all cups
import os, json, urllib.request
key = os.environ.get("SPORTAPI_KEY", "")
req = urllib.request.Request("https://sportapi.ai/api/leagues", headers={"X-API-Key": key})
with urllib.request.urlopen(req, timeout=30) as r:
    data = json.loads(r.read().decode("utf-8"))
for group in data.get("data", []):
    country = group.get("country", "")
    # Print everything for England + Europe (where cups live) + World (Friendlies)
    if country in ("England", "Europe", "World"):
        print(f"--- {country} ---")
        for lg in group.get("leagues", []):
            print(f'{lg.get("id")} - {lg.get("name")} - {country}')
