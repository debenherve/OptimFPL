# scripts/fetch_pl_teams_intl.py
# Once-daily pull: PL teams in Europe/Cups + internationals
# Output: cache/pl_teams_europe_cups_intl.json + cache/index.json
import os, json, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

KEY = os.environ.get("SPORTAPI_KEY", "")
BASE = "https://sportapi.ai/api"
OUT = Path("cache/pl_teams_europe_cups_intl.json")
INDEX = Path("cache/index.json")

# IDs confirmed from list_leagues v2 run (2026-12-03)
COMPETITIONS = {
    # Club - Europe / Cups - PL teams involved
    "UCL": 18,    # UEFA Champions League
    "UEL": 22,    # UEFA Europa League
    "UECL": 23,   # UEFA Conference League
    "FAC": 58,    # FA Cup
    "EFL": 25,    # English League Cup (Carabao Cup)
    "CSH": 26,    # English Community Shield (FA Community Shield) - 1 match / season
    "USC": 27,    # UEFA Super Cup - PL team often involved
    # Internationals
    "UNL": 35,       # UEFA Nations League
    "WCQ_EUR": 74,   # FIFA World Cup Qualifying - European
    "WCQ_AFR": 103,  # FIFA World Cup Qualifying - African
    "WCQ_ASIA": 110, # FIFA World Cup Qualifying - Asia
    "WCQ_NCA": 104,  # FIFA World Cup Qualifying - North/Central America
    "WCQ_SAM": 105,  # FIFA World Cup Qualifying - South America
    "WCQ_INT": 75,   # FIFA World Cup Qualifying - Intercontinental
    "WC": 14022,     # FIFA World Cup
    "INTL": 71,      # Internationals (World) - catches Euro / other internationals not listed separately
    "FRIENDLY": 42234, # Friendly
}

def get(path):
    req = urllib.request.Request(BASE + path, headers={"X-API-Key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code} for {path}: {e.read()[:300]}")
        return None
    except Exception as e:
        print(f"ERR {path}: {e}")
        return None

def main():
    all_matches = []
    for code, lid in COMPETITIONS.items():
        print(f"Pulling {code} (league {lid})...")
        data = get(f"/fixtures/league/{lid}")
        fixtures = []
        if data:
            if isinstance(data.get("data"), list):
                fixtures = data["data"]
            elif isinstance(data, list):
                fixtures = data
        print(f"  {code}: {len(fixtures)} fixtures")
        for m in fixtures:
            all_matches.append({
                "competition": code,
                "league_id": lid,
                "id": m.get("id"),
                "date": m.get("date"),
                "datetime": m.get("datetime"),
                "kickoff_utc": m.get("kickoff_utc"),
                "status": m.get("status"),
                "home_id": m.get("home_id"),
                "home_team": m.get("home_team"),
                "away_id": m.get("away_id"),
                "away_team": m.get("away_team"),
                "home_score": m.get("home_score"),
                "away_score": m.get("away_score"),
                "league_name": m.get("league_name"),
                "raw": m,
            })
    enriched = 0
    for m in all_matches:
        if m.get("status") in ("Finished", "FT", "Full Time"):
            detail = get(f"/fixtures/{m['id']}")
            if detail and isinstance(detail.get("data"), dict):
                m["players"] = detail["data"].get("players") or detail["data"].get("lineups") or []
                enriched += 1
    print(f"Enriched {enriched} finished matches with player data")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fetchedAt": datetime.now(timezone.utc).isoformat(),
        "source": "SportAPI",
        "competitions": COMPETITIONS,
        "matches": all_matches,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    INDEX.write_text(json.dumps({"fetchedAt": payload["fetchedAt"], "matches": len(all_matches), "file": "pl_teams_europe_cups_intl.json"}, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT} - {len(all_matches)} matches")

if __name__ == "__main__":
    main()
