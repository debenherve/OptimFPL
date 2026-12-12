# scripts/diag_brighton_monaco_json.py
# Fetches EVERYTHING for Brighton - Monaco (19013278) and dumps it raw to JSON.
# No parsing, no filtering - so we can see the exact shape SportAPI returns.
import os, json, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

KEY = os.environ.get("SPORTAPI_KEY", "")
BASE = "https://sportapi.ai/api"
FID = 19013278  # Brighton - Monaco, 2026-12-10, UECL
OUT = Path("cache/diag_brighton_monaco.json")

def fetch(path):
    req = urllib.request.Request(BASE + path, headers={"X-API-Key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8")
            try:
                parsed = json.loads(body)
            except Exception:
                parsed = None
            return {"path": path, "http": 200, "bytes": len(body), "parsed": parsed, "raw_preview": body[:2000]}
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8")
        except Exception:
            body = ""
        return {"path": path, "http": e.code, "bytes": len(body), "parsed": None, "raw_preview": body[:2000]}
    except Exception as e:
        return {"path": path, "http": None, "bytes": 0, "parsed": None, "error": str(e), "raw_preview": ""}

def main():
    paths = [
        f"/fixtures/{FID}",
        f"/fixtures/{FID}/lineups",
        f"/fixtures/{FID}/stats",
        f"/fixtures/{FID}/events",
        "/fixtures/date/2026-12-10",
    ]
    results = []
    for p in paths:
        print(f"Fetching {p} ...")
        results.append(fetch(p))

    # Also summarise the lineups shape, so you don't have to dig through raw JSON
    summary = {}
    for res in results:
        if res["path"] == f"/fixtures/{FID}/lineups" and res.get("parsed"):
            parsed = res["parsed"]
            summary["lineups_top_keys"] = list(parsed.keys()) if isinstance(parsed, dict) else str(type(parsed))
            summary["lineups_available"] = parsed.get("available") if isinstance(parsed, dict) else None
            d = parsed.get("data") if isinstance(parsed, dict) else None
            summary["lineups_data_type"] = str(type(d))
            summary["lineups_data_keys"] = list(d.keys()) if isinstance(d, dict) else None
            if isinstance(d, dict):
                for side in ("home", "away"):
                    team = d.get(side)
                    summary[f"{side}_type"] = str(type(team))
                    summary[f"{side}_keys"] = list(team.keys()) if isinstance(team, dict) else None
                    if isinstance(team, dict):
                        for k, v in team.items():
                            summary[f"{side}.{k}_type"] = str(type(v))
                            summary[f"{side}.{k}_len"] = len(v) if isinstance(v, list) else None
                            if isinstance(v, list) and v and isinstance(v[0], dict):
                                summary[f"{side}.{k}_first_keys"] = list(v[0].keys())
                                summary[f"{side}.{k}_first"] = v[0]

    payload = {
        "fetchedAt": datetime.now(timezone.utc).isoformat(),
        "fixture_id": FID,
        "fixture": "Brighton & Hove Albion - Monaco, 2026-12-10, UECL",
        "summary": summary,
        "results": results,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} - {OUT.stat().st_size} bytes")
    print("SUMMARY:", json.dumps(summary, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
