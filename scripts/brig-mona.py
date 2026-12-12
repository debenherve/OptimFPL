import os, json, urllib.request, urllib.error
KEY = os.environ.get("SPORTAPI_KEY", "")
BASE = "https://sportapi.ai/api"
FID = 19013278  # Brighton - Monaco, 2026-12-10

def get(path):
    req = urllib.request.Request(BASE + path, headers={"X-API-Key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8")
            print(f"{path} -> HTTP 200 bytes={len(body)}")
            return json.loads(body), body
    except urllib.error.HTTPError as e:
        print(f"{path} -> HTTP {e.code}")
        return None, ""

# 1. Detail
detail, _ = get(f"/fixtures/{FID}")
if detail:
    fx = detail.get("fixture") or detail.get("data") or {}
    print("detail top keys:", list(detail.keys()))
    print("fixture keys:", list(fx.keys()) if isinstance(fx, dict) else type(fx))
    print("events:", len(fx.get("events", [])) if isinstance(fx, dict) else "?")
    for ev in (fx.get("events") or [])[:5]:
        print("  event:", ev)

# 2. Lineups - the one the script uses
lineups, raw = get(f"/fixtures/{FID}/lineups")
if lineups:
    print("\nlineups top keys:", list(lineups.keys()))
    print("available:", lineups.get("available"))
    d = lineups.get("data")
    print("data type:", type(d), "keys:", list(d.keys()) if isinstance(d, dict) else d)
    if isinstance(d, dict):
        for side in ("home", "away"):
            team = d.get(side)
            print(f"\n{side} type:", type(team), "keys:", list(team.keys()) if isinstance(team, dict) else team)
            if isinstance(team, dict):
                for k, v in team.items():
                    print(f"  {side}.{k}: type={type(v).__name__} len={len(v) if isinstance(v, list) else v}")
                    if isinstance(v, list) and v:
                        print(f"    first item: {v[0]}")
                        print(f"    first item keys: {list(v[0].keys()) if isinstance(v[0], dict) else type(v[0])}")
    else:
        print("RAW lineups first 2000 chars:", raw[:2000])
