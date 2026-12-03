# scripts/diag_sportapi2.py - finds the real fixtures endpoint
import os, json, urllib.request, urllib.error
KEY = os.environ.get("SPORTAPI_KEY", "")
BASE = "https://sportapi.ai/api"
CANDIDATES = [
    "/fixtures/league/18",
    "/fixtures/league/18/",
    "/fixtures?league_id=18",
    "/fixtures?league=18",
    "/fixtures/league/18/fixtures",
    "/leagues/18/fixtures",
    "/league/18/fixtures",
    "/fixtures/18",
    "/fixture/league/18",
    "/v1/fixtures/league/18",
    "/v1/fixtures?league_id=18",
    "/fixtures/league/18?date=2026-11-24",
    "/fixtures/league/18?from=2026-11-01&to=2026-12-03",
]
for path in CANDIDATES:
    url = BASE + path
    req = urllib.request.Request(url, headers={"X-API-Key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
            print(f"{path} -> HTTP {r.status} bytes={len(raw)} preview={raw[:220]!r}")
    except urllib.error.HTTPError as e:
        try: body = e.read().decode("utf-8")[:220]
        except Exception: body = ""
        print(f"{path} -> HTTPError {e.code} preview={body!r}")
    except Exception as e:
        print(f"{path} -> ERR {type(e).__name__}: {e}")
