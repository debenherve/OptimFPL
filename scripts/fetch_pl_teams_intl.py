# scripts/diag_sportapi5.py - all events + lineup sub-endpoint probe
import os, json, urllib.request, urllib.error
KEY = os.environ.get("SPORTAPI_KEY", "")
BASE = "https://sportapi.ai/api"
FID = os.environ.get("FIXTURE_ID", "18537265")  # Arsenal v Dortmund
def fetch(path):
    req = urllib.request.Request(BASE + path, headers={"X-API-Key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        try: return e.code, e.read().decode("utf-8")[:300]
        except Exception: return e.code, ""
    except Exception as e:
        return -1, str(e)
# 1) ALL events
status, raw = fetch(f"/fixtures/{FID}")
data = json.loads(raw)
fx = data.get("fixture") or {}
print(f"=== EVENTS for fixture {FID} ({fx.get('home_team')} v {fx.get('away_team')}) ===")
for ev in fx.get("events") or []:
    print(" ", json.dumps(ev, ensure_ascii=False))
print(f"Total events: {len(fx.get('events') or [])}")
# 2) Sub-endpoint probes
print("\n=== Sub-endpoint probes ===")
for path in [
    f"/fixtures/{FID}/lineups", f"/fixtures/{FID}/lineup",
    f"/fixtures/{FID}/players", f"/fixtures/{FID}/stats",
    f"/fixtures/{FID}/events", f"/fixtures/{FID}/statistics",
    f"/fixtures/{FID}/lineups/home", f"/fixtures/{FID}/squads",
    f"/fixtures/{FID}/teams", f"/lineups/{FID}", f"/players/{FID}",
]:
    status, raw = fetch(path)
    print(f"{path} -> HTTP {status} bytes={len(raw)} preview={raw[:300]!r}")
