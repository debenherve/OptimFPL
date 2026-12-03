# scripts/diag_sportapi.py - run: SPORTAPI_KEY=xxx python scripts/diag_sportapi.py
import os, json, urllib.request, urllib.error
KEY = os.environ.get("SPORTAPI_KEY", "")
print("KEY set:", bool(KEY), "len:", len(KEY))
BASE = "https://sportapi.ai/api"
for lid, name in [(18, "UCL"), (35, "UNL")]:
    url = f"{BASE}/fixtures/league/{lid}"
    print(f"\n=== {name} league {lid} ===")
    print("URL:", url)
    req = urllib.request.Request(url, headers={"X-API-Key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
            print("HTTP:", r.status, "bytes:", len(raw))
            print("RAW first 1000 chars:", raw[:1000])
            data = json.loads(raw)
            print("Top-level type:", type(data).__name__, "keys:", list(data.keys()) if isinstance(data, dict) else f"list len {len(data)}")
            if isinstance(data, dict):
                for k, v in data.items():
                    print(f"  key={k!r} type={type(v).__name__} len={len(v) if hasattr(v, '__len__') else v}")
                    if isinstance(v, dict):
                        print(f"    nested keys: {list(v.keys())[:20]}")
                        for nk, nv in list(v.items())[:5]:
                            print(f"      {nk!r}: type={type(nv).__name__} len={len(nv) if hasattr(nv, '__len__') else nv}")
                    if isinstance(v, list) and v:
                        print(f"    first item keys: {list(v[0].keys())[:30] if isinstance(v[0], dict) else v[0]}")
    except urllib.error.HTTPError as e:
        print("HTTPError:", e.code, e.read().decode("utf-8")[:1000])
    except Exception as e:
        print("ERR:", type(e).__name__, e)
