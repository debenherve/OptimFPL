# scripts/diag_sportapi4.py - full key dump for ONE fixture
import os, json, urllib.request
KEY = os.environ.get("SPORTAPI_KEY", "")
BASE = "https://sportapi.ai/api"
FID = os.environ.get("FIXTURE_ID", "18537265")  # Arsenal v Dortmund
req = urllib.request.Request(f"{BASE}/fixtures/{FID}", headers={"X-API-Key": KEY})
with urllib.request.urlopen(req, timeout=30) as r:
    raw = r.read().decode("utf-8")
data = json.loads(raw)
print("Top keys:", list(data.keys()))
fx = data.get("fixture") or data.get("data") or {}
print(f"\nFixture keys ({len(fx)} total):")
for k, v in fx.items():
    t = type(v).__name__
    ln = f"len={len(v)}" if hasattr(v, "__len__") else ""
    print(f"  {k!r}: {t} {ln}")
    if isinstance(v, list) and v and isinstance(v[0], dict):
        print(f"      first item keys: {list(v[0].keys())}")
        print(f"      first item: {json.dumps(v[0], ensure_ascii=False)[:600]}")
    elif isinstance(v, dict):
        print(f"      nested keys: {list(v.keys())[:20]}")
        # one level deeper for lineup-like dicts
        for nk, nv in list(v.items())[:4]:
            if isinstance(nv, list) and nv and isinstance(nv[0], dict):
                print(f"        {nk!r}: list len={len(nv)} first keys={list(nv[0].keys())}")
                print(f"        first: {json.dumps(nv[0], ensure_ascii=False)[:500]}")
            elif isinstance(nv, dict):
                print(f"        {nk!r}: dict keys={list(nv.keys())[:10]}")
