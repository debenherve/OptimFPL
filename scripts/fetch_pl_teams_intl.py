# scripts/fetch_pl_teams_intl.py  TEST - UCL + UNL only
# Do NOT deploy as the real script. Writes to cache/test_ucl_unl.json only.
# Once-daily pull: PL teams in Europe/Cups + internationals
# v7 change: club competitions are FILTERED to matches involving a PL team.
# CSKA Sofia v Trabzonspor etc. are dropped entirely - they were noise that
# caused hundreds of useless /fixtures/{id} calls and rate-limit loss on UCL.
# Internationals (UNL/WCQ/WC/INTL) stay unfiltered - every game counts.
# Output: cache/pl_teams_europe_cups_intl.json + cache/index.json
# Never overwrites a good cache with an empty/failed fetch.
import os, json, time, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta, date
from pathlib import Path

KEY = os.environ.get("SPORTAPI_KEY", "")
BASE = "https://sportapi.ai/api"
OUT = Path("cache/test_ucl_unl.json")
INDEX = Path("cache/test_index.json")
COMPETITIONS = {
    "UCL": 18, "UNL": 35,
}
INTL_CODES = {"UNL","WCQ_EUR","WCQ_AFR","WCQ_ASIA","WCQ_NCA","WCQ_SAM","WCQ_INT","WC","INTL"}
# PL 2026-27 incl. Coventry (promoted). Match on normalised team name.
# 2026-27 Premier League, verified 2026-12-03:
# West Ham + Wolves RELEGATED to Championship, Hull + Ipswich PROMOTED.
# Coventry stays in. Do NOT re-add West Ham/Wolves without re-checking.
PL_TEAMS = {
    "arsenal","aston villa","afc bournemouth","bournemouth","brentford",
    "brighton & hove albion","brighton","chelsea","coventry city","coventry",
    "crystal palace","everton","fulham","hull city","hull","ipswich town","ipswich",
    "leeds united","leeds","liverpool",
    "manchester city","man city","manchester united","man united","newcastle united",
    "newcastle","nottingham forest","forest","sunderland","tottenham hotspur",
    "tottenham","spurs",
}
FT = {"FT", "Finished", "Full Time", "FullTime", "AET", "FT_PEN", "After Extra Time"}

def norm(s): return " ".join(str(s or "").lower().replace("&","and").split())
def is_pl_match(m):
    return norm(m.get("home_team")) in PL_TEAMS or norm(m.get("away_team")) in PL_TEAMS

def get(path, retries=2):
    for attempt in range(retries + 1):
        req = urllib.request.Request(BASE + path, headers={"X-API-Key": KEY})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            print(f"HTTP {e.code} for {path}")
            if e.code == 429 and attempt < retries:
                time.sleep(5 * (attempt + 1)); continue
            return None
        except Exception as e:
            print(f"ERR {path}: {e}")
            if attempt < retries:
                time.sleep(2); continue
            return None
    return None

def parse_date(s):
    try: return date.fromisoformat(str(s)[:10])
    except Exception: return None

def as_list(v):
    if isinstance(v, list): return v
    if isinstance(v, dict): return [v]
    return []

def norm_player(p, side):
    if not isinstance(p, dict): return None
    name = p.get("name") or p.get("player_name") or p.get("player") or ""
    if isinstance(name, dict): name = name.get("name", "")
    if not name: return None
    mins = p.get("minutes") or p.get("minutes_played") or p.get("played")
    if mins is None:
        started = p.get("is_starter") or p.get("starter") or p.get("starting") or p.get("position") not in (None, "Substitute", "Bench", "Sub")
        sub_in = p.get("sub_in") or p.get("substituted_in") or p.get("in_minute")
        sub_out = p.get("sub_out") or p.get("substituted_out") or p.get("out_minute")
        if started: mins = 90 if sub_out is None else int(sub_out or 90)
        elif sub_in is not None: mins = max(0, 90 - int(sub_in))
        else: mins = 0
    try: mins = int(mins)
    except Exception: mins = 0
    def _int(v):
        try: return int(v or 0)
        except Exception: return 0
    return {"name": str(name), "minutes": max(0, mins), "goals": _int(p.get("goals") or p.get("goal")),
            "assists": _int(p.get("assists") or p.get("assist")),
            "team_side": side, "position": str(p.get("position") or p.get("pos") or ""),
            "shirt": p.get("shirt") or p.get("number") or p.get("jersey")}

def players_from_detail(detail):
    d = detail.get("data") if isinstance(detail, dict) else detail
    if isinstance(d, list): d = d[0] if d else {}
    if not isinstance(d, dict): return None
    for key in ("players", "player_stats", "statistics"):
        if isinstance(d.get(key), list) and d[key]:
            out = []
            for p in d[key]:
                side = p.get("team_side") or ("home" if p.get("team_id") == d.get("home_id") else "away")
                n = norm_player(p, side)
                if n: out.append(n)
            if out: return out
    lineups = d.get("lineups") or d.get("lineup")
    out = []
    if isinstance(lineups, dict):
        for side, lst in (("home", lineups.get("home")), ("away", lineups.get("away"))):
            for p in as_list(lst):
                n = norm_player(p, side)
                if n: out.append(n)
    elif isinstance(lineups, list):
        for entry in lineups:
            if not isinstance(entry, dict): continue
            side = "home" if str(entry.get("side") or entry.get("team_side") or "").lower().startswith("home") else "away"
            if entry.get("team_id") is not None and d.get("home_id") is not None:
                side = "home" if entry.get("team_id") == d.get("home_id") else "away"
            for p in as_list(entry.get("players") or entry.get("starting") or []) + as_list(entry.get("substitutes") or entry.get("bench") or []):
                n = norm_player(p, side)
                if n: out.append(n)
    return out or None

def main():
    today = datetime.now(timezone.utc).date()
    # v8: window applies to KEEPING matches, not only to enrichment.
    # v7 kept every match the league endpoint ever returned (2025 WCQ, 2025 CSH...).
    # TEST ONLY: -30/+14 so UNL games from 11/11/2026 are included
    # (11 Nov is 22 days before 03 Dec, so -14 cut them off at 19 Nov).
    win_start, win_end = today - timedelta(days=30), today + timedelta(days=14)
    all_matches, enriched, skipped_non_pl = [], 0, 0
    for code, lid in COMPETITIONS.items():
        print(f"Pulling {code} (league {lid})...")
        data = get(f"/fixtures/league/{lid}")
        fixtures = []
        if data:
            if isinstance(data.get("data"), list): fixtures = data["data"]
            elif isinstance(data, list): fixtures = data
        for m in fixtures:
            if not isinstance(m, dict): continue
            # v8: drop anything outside -14/+14 days FIRST, for every competition.
            d0 = parse_date(m.get("date"))
            if d0 is None or not (win_start <= d0 <= win_end):
                continue
            # Club comps: PL team only. Intl: keep all.
            if code not in INTL_CODES and not is_pl_match(m):
                skipped_non_pl += 1; continue
            all_matches.append({
                "competition": code, "league_id": lid, "id": m.get("id"),
                "date": m.get("date"), "datetime": m.get("datetime"), "kickoff_utc": m.get("kickoff_utc"),
                "status": m.get("status"), "minute": m.get("minute"),
                "home_id": m.get("home_id"), "home_team": m.get("home_team"),
                "away_id": m.get("away_id"), "away_team": m.get("away_team"),
                "home_score": m.get("home_score"), "away_score": m.get("away_score"),
                "league_name": m.get("league_name"), "stage": m.get("stage"),
            })
    seen, dedup = set(), []
    for m in all_matches:
        if m.get("id") in seen: continue
        seen.add(m.get("id")); dedup.append(m)
    all_matches = dedup
    for m in all_matches:
        status = str(m.get("status") or ""); d = parse_date(m.get("date"))
        if status in FT and d and win_start <= d <= win_end:
            detail = get(f"/fixtures/{m['id']}")
            players = players_from_detail(detail) if detail else None
            # v8: CSKA Sofia v Trabzonspor returned all-0 minutes yet goals
            # for Salah/Onana etc. - a bogus/predicted lineup. Discard it
            # rather than caching lies; a later run can re-fetch it.
            if players and status in FT and sum(p.get("minutes", 0) for p in players) == 0:
                print(f"  BOGUS lineup (all 0') discarded for FT {m['id']} {m.get('home_team')} v {m.get('away_team')}")
                players = None
            if players:
                m["players"] = players; enriched += 1
            else:
                print(f"  NO players for FT {m['id']} {m.get('home_team')} v {m.get('away_team')}")
            time.sleep(0.2)
    print(f"Kept {len(all_matches)} matches, skipped {skipped_non_pl} non-PL club games, enriched {enriched} FT")
    if not all_matches:
        print("REFUSING to overwrite cache with empty fetch"); return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {"fetchedAt": datetime.now(timezone.utc).isoformat(), "source": "SportAPI",
               "competitions": COMPETITIONS, "matches": all_matches,
               "note": "TEST ONLY: UCL + UNL. Club comps filtered to PL teams only. No Premier League - PL is FPL direct"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    INDEX.write_text(json.dumps({"fetchedAt": payload["fetchedAt"], "matches": len(all_matches),
                                 "enriched": enriched, "file": "pl_teams_europe_cups_intl.json"}, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT} - {len(all_matches)} matches")

if __name__ == "__main__":
    main()
