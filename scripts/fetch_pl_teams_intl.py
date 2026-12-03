# scripts/fetch_pl_teams_intl.py - v4 OPTIMIZED
# - NO Premier League (24) - PL stays on FPL direct in app. This cache is Europe/Cups/Internationals ONLY.
# - Date scan: -14 to +14 days = 29 calls
# - League fallback: 17 calls
# - Enrich: finished matches from last 7 days only, 2 calls each
# - Persistent cache: loads yesterday's JSON, keeps old matches, only adds/updates new ones
# Total per run: ~100-130 calls, ~3000-3900/month - safely under Free 1000/day, 7000/month
# Docs: https://sportapi.ai/docs#leagues
# - GET /fixtures/date/{YYYY-MM-DD} -> {"data": [...]}
# - GET /fixtures/{id} -> {"fixture": {..., "events": [...]}}
# - GET /fixtures/{id}/lineups -> {"data": {"home": {"starters": [{name, mins_played}], "subs": [...]}}}
import os, json, urllib.request, urllib.error
from datetime import datetime, timezone, date, timedelta
from pathlib import Path

KEY = os.environ.get("SPORTAPI_KEY", "")
BASE = "https://sportapi.ai/api"
OUT = Path("cache/pl_teams_europe_cups_intl.json")
INDEX = Path("cache/index.json")

# NO PL (24) here on purpose - PL is FPL direct
COMPETITIONS = {
    "UCL": 18, "UEL": 22, "UECL": 23, "FAC": 58,
    "EFL": 25, "CSH": 26, "USC": 27,
    "UNL": 35, "WCQ_EUR": 74, "WCQ_AFR": 103, "WCQ_ASIA": 110,
    "WCQ_NCA": 104, "WCQ_SAM": 105, "WCQ_INT": 75, "WC": 14022,
    "INTL": 71, "FRIENDLY": 42234,
}
ID_TO_CODE = {v: k for k, v in COMPETITIONS.items()}

def get(path):
    req = urllib.request.Request(BASE + path, headers={"X-API-Key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code} {path}")
        return None
    except Exception as e:
        print(f"ERR {path}: {e}")
        return None

def main():
    # Load yesterday's cache - old finished matches never change, don't re-fetch them
    old = {}
    if OUT.exists():
        try:
            prev = json.loads(OUT.read_text(encoding="utf-8"))
            for m in prev.get("matches", []):
                if m.get("id"):
                    old[m["id"]] = m
            print(f"Loaded {len(old)} matches from previous cache")
        except Exception as e:
            print(f"Could not load previous cache: {e}")
    seen = dict(old)  # start from cache
    today = date.today()
    # 1) Date scan: -14 to +14 = 29 calls
    for offset in range(-14, 15):
        day = today + timedelta(days=offset)
        data = get(f"/fixtures/date/{day.isoformat()}") or {}
        for m in data.get("data") or []:
            code = ID_TO_CODE.get(m.get("league_id"))
            if code and m.get("id"):
                # Keep existing players if we already enriched this match before
                prev_players = seen.get(m["id"], {}).get("players")
                seen[m["id"]] = {
                    "competition": code, "league_id": m.get("league_id"),
                    "id": m.get("id"), "date": m.get("date"), "datetime": m.get("datetime"),
                    "kickoff_utc": m.get("kickoff_utc"), "status": m.get("status"),
                    "minute": m.get("minute"),
                    "home_id": m.get("home_id"), "home_team": m.get("home_team"),
                    "away_id": m.get("away_id"), "away_team": m.get("away_team"),
                    "home_score": m.get("home_score"), "away_score": m.get("away_score"),
                    "league_name": m.get("league_name"), "stage": m.get("stage"),
                }
                if prev_players:
                    seen[m["id"]]["players"] = prev_players
    print(f"After date scan (-14/+14): {len(seen)} total (incl. cached)")
    # 2) League fallback: 17 calls - catches anything outside window
    for code, lid in COMPETITIONS.items():
        data = get(f"/leagues/{lid}") or {}
        for key in ("upcoming_fixtures", "recent_results"):
            for m in data.get(key, []) or []:
                if m.get("id") and m["id"] not in seen:
                    seen[m["id"]] = {
                        "competition": code, "league_id": lid, "id": m.get("id"),
                        "date": m.get("date"), "datetime": m.get("datetime"),
                        "status": "FT" if m.get("home_score") is not None else "Scheduled",
                        "home_team": m.get("home_team"), "away_team": m.get("away_team"),
                        "home_score": m.get("home_score"), "away_score": m.get("away_score"),
                    }
    # 3) Enrich ONLY finished matches from last 7 days that don't already have players
    cutoff = today - timedelta(days=7)
    enriched = 0
    skipped_cached = 0
    for m in list(seen.values()):
        if str(m.get("status")) not in ("FT", "AET", "PENS"):
            continue
        if m.get("players"):
            skipped_cached += 1
            continue
        # Only recent finished - old ones were already enriched in previous runs
        try:
            mdate = date.fromisoformat(str(m.get("date"))[:10])
        except Exception:
            continue
        if mdate < cutoff:
            continue
        fid = m["id"]
        lin = get(f"/fixtures/{fid}/lineups") or {}
        players = {}
        ld = lin.get("data") or {}
        for side in ("home", "away"):
            for grp in ("starters", "subs"):
                for p in (ld.get(side, {}) or {}).get(grp, []) or []:
                    name = p.get("name")
                    if name:
                        players[name] = {"name": name, "minutes": p.get("mins_played") or 0, "goals": 0, "assists": 0, "team_side": side, "position": p.get("position"), "shirt": p.get("shirt")}
        det = get(f"/fixtures/{fid}") or {}
        fx = det.get("fixture") or {}
        for ev in fx.get("events", []) or []:
            et = str(ev.get("event_type", "")).lower()
            pname = ev.get("player_name")
            if not pname:
                continue
            if pname not in players:
                players[pname] = {"name": pname, "minutes": 0, "goals": 0, "assists": 0, "team_side": ev.get("team_side")}
            if et == "goal":
                players[pname]["goals"] += 1
            elif et in ("assist", "goal_assist"):
                players[pname]["assists"] += 1
        if players:
            m["players"] = list(players.values())
            enriched += 1
    print(f"Enriched {enriched} new finished matches, skipped {skipped_cached} already cached")
    all_matches = list(seen.values())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {"fetchedAt": datetime.now(timezone.utc).isoformat(), "source": "SportAPI", "competitions": COMPETITIONS, "matches": all_matches, "note": "No Premier League - PL is FPL direct"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    INDEX.write_text(json.dumps({"fetchedAt": payload["fetchedAt"], "matches": len(all_matches), "file": "pl_teams_europe_cups_intl.json"}, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT} - {len(all_matches)} matches")

if __name__ == "__main__":
    main()
