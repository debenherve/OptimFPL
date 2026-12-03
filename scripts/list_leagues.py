# scripts/list_leagues.py
# Run once to get ALL SportAPI competition IDs - then paste them into fetch_pl_teams_intl.py
# Run locally: SPORTAPI_KEY=xxx python scripts/list_leagues.py
# Or in GitHub Action: add a temporary step with same command, check logs
import os, json, urllib.request
key = os.environ.get("SPORTAPI_KEY", "")
req = urllib.request.Request("https://sportapi.ai/api/leagues", headers={"X-API-Key": key})
with urllib.request.urlopen(req, timeout=30) as r:
    data = json.loads(r.read().decode("utf-8"))
# data = {"success": True, "data": [{"country": "England", "leagues": [{"id": 24, "name": "Premier League"}, ...]}, ...]}
for group in data.get("data", []):
    country = group.get("country", "")
    for lg in group.get("leagues", []):
        name = lg.get("name", "")
        # Print only what you need - PL teams + internationals
        if any(k in name.lower() for k in ["premier", "champions league", "europa", "conference", "fa cup", "efl", "carabao", "nations league", "world cup", "euro", "friendly", "championship"]):
            print(f'{lg.get("id")} - {name} - {country}')
