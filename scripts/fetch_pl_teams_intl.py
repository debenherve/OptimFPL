# scripts/diag_sportapi3.py - find the DATE-list endpoint (league-list does not exist)
import os, json, urllib.request, urllib.error
KEY = os.environ.get("SPORTAPI_KEY", "")
BASE = "https://sportapi.ai/api"
D = "2026-11-24"  # a UCL matchday - should return many fixtures if date-list works
CANDIDATES = [
    f"/fixtures?date={D}",
    f"/fixtures/date/{D}",
    f"/fixtures/day/{D}",
    f"/fixtures/{D}",
    f"/fixtures?from={D}&to={D}",
    f"/fixtures?start={D}&end={D}",
    f"/fixtures?from_date={D}&to_date={D}",
    f"/fixtures?date_from={D}&date_to={D}",
    f"/fixtures?league_id=18&date={D}",
    f"/fixtures?league=18&date={D}",
    "/fixtures",
    "/leagues",
    "/leagues/18",
    "/league/18",
    "/fixtures?league_id=18&season=2026",
    "/fixtures?league_id=18&season=2026-2027",
    "/fixtures/league/18/season/2026",
    "/fixtures/league/18?season=2026",
]
for path in CANDIDATES:
    url = BASE + path
    req = urllib.request.Request(url, headers={"X-API-Key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
            # show keys / first fixture keys if JSON, not just preview
            try:
                data = json.loads(raw)
                if isinstance(data, dict):
                    info = f"keys={list(data.keys())}"
                    for k in ("fixtures","data","fixture"):
                        if k in data and isinstance(data[k], list):
                            info += f" | {k}: list len={len(data[k])}"
                            if data[k] and isinstance(data[k][0], dict):
                                info += f" first keys={list(data[k][0].keys())[:15]}"
                        elif k in data and isinstance(data[k], dict):
                            info += f" | {k}: dict keys={list(data[k].keys())[:15]}"
                else:
                    info = f"list len={len(data)}"
            except Exception:
                info = "not JSON"
            print(f"{path} -> HTTP {r.status} bytes={len(raw)} {info} preview={raw[:180]!r}")
    except urllib.error.HTTPError as e:
        try: body = e.read().decode("utf-8")[:180]
        except Exception: body = ""
        print(f"{path} -> HTTPError {e.code} preview={body!r}")
    except Exception as e:
        print(f"{path} -> ERR {type(e).__name__}: {e}")
