# scripts/fetch_pl_teams_intl.py  v12
# v9 REWRITE: /fixtures/league/{id} DOES NOT EXIST - it returns a welcome page.
# Real endpoints (verified 2026-12-03):
#   GET /fixtures/date/{YYYY-MM-DD}  -> {"success":true,"date":...,"data":[{id,home_id,away_id,date,...,league_id,league_name,status,...}]}
#   GET /fixtures/{id}              -> {"success":true,"fixture":{...}}
#   GET /leagues/{id}               -> {"success":true,...,"teams":[{id,name,...}]}
# Strategy: loop over dates in window, keep only our leagues,
# club comps filtered to PL teams (via id->name map built from /leagues/{id}),
# internationals unfiltered. Never overwrite good cache with empty fetch.
import os, json, time, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta, date
from pathlib import Path

KEY = os.environ.get("SPORTAPI_KEY", "")
BASE = "https://sportapi.ai/api"
OUT = Path("cache/pl_teams_europe_cups_intl.json")
INDEX = Path("cache/index.json")
COMPETITIONS = {
    "UCL": 18, "UEL": 22, "UECL": 23, "FAC": 58, "EFL": 25, "CSH": 26, "USC": 27,
    "UNL": 35, "WCQ_EUR": 74, "WCQ_AFR": 103, "WCQ_ASIA": 110, "WCQ_NCA": 104,
    "WCQ_SAM": 105, "WCQ_INT": 75, "WC": 14022, "INTL": 71,
    # FRIENDLY 42234 REMOVED: club friendlies worldwide, not internationals.
}
LEAGUE_BY_ID = {v: k for k, v in COMPETITIONS.items()}
INTL_CODES = {"UNL","WCQ_EUR","WCQ_AFR","WCQ_ASIA","WCQ_NCA","WCQ_SAM","WCQ_INT","WC","INTL"}
PL_TEAMS = {
    "arsenal","aston villa","afc bournemouth","bournemouth","brentford",
    "brighton and hove albion","brighton","chelsea","coventry city","coventry",
    "crystal palace","everton","fulham","hull city","hull","ipswich town","ipswich",
    "leeds united","leeds","liverpool",
    "manchester city","man city","manchester united","man united","newcastle united",
    "newcastle","nottingham forest","forest","sunderland","tottenham hotspur",
    "tottenham","spurs",
}
FT = {"FT", "Finished", "Full Time", "FullTime", "AET", "FT_PEN", "After Extra Time"}

def norm(s): return " ".join(str(s or "").lower().replace("&","and").replace("-"," ").split())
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
def unwrap_detail(detail):
    if not isinstance(detail, dict): return {}
    for k in ("fixture", "data", "match"):
        v = detail.get(k)
        if isinstance(v, dict): return v
        if isinstance(v, list) and v and isinstance(v[0], dict): return v[0]
    return detail
def name_from_detail(d):
    # try every plausible name field, return (home_name, away_name)
    def pick(prefix):
        for key in (f"{prefix}_team", prefix, f"{prefix}_name"):
            v = d.get(key)
            if isinstance(v, dict): return v.get("name")
            if isinstance(v, str) and v: return v
        obj = d.get(prefix)
        if isinstance(obj, dict): return obj.get("name")
        return None
    return pick("home"), pick("away")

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

def _player_key(name):
    # v12 FIX: initial + surname, NOT surname alone.
    # v10/v11 bug: "Javi Rodriguez" (Celta) and "A. Rodriguez" (Bournemouth)
    # share surname "rodriguez", so A. Rodriguez's goal was credited to BOTH.
    # "Javi Rodriguez" -> ("j","rodriguez"); "A. Rodriguez" -> ("a","rodriguez")
    import unicodedata, re as _re
    n = str(name or "").strip().lower()
    n = "".join(c for c in unicodedata.normalize("NFD", n) if unicodedata.category(c) != "Mn")
    parts = n.replace(".", " ").split()
    if not parts: return ("", "")
    surname = _re.sub(r"[^a-z]", "", parts[-1])
    first = parts[0]
    initial = first[0] if first else ""
    return (initial, surname)

def players_from_lineups(lineups_resp, events):
    # lineups_resp: {"data": {"home": {"starters": [...], "substitutes"/"bench"/"subs": [...]}, "away": {...}}}
    d = lineups_resp.get("data") if isinstance(lineups_resp, dict) else None
    if not isinstance(d, dict): return None
    # goals/assists per player from fixture events
    ga = {}  # surname -> {"goals": n, "assists": n}
    for ev in events or []:
        if not isinstance(ev, dict): continue
        t = str(ev.get("event_type") or "").lower()
        # v12: own goals do NOT credit the scorer - skip them entirely
        info = str(ev.get("extra_info") or "").lower()
        if "own" in t or "own" in info: continue
        if t not in ("goal", "assist"): continue
        k = _player_key(ev.get("player_name"))
        if not k: continue
        ga.setdefault(k, {"goals": 0, "assists": 0})
        if t == "goal": ga[k]["goals"] += 1
        else: ga[k]["assists"] += 1
    out = []
    for side in ("home", "away"):
        team = d.get(side)
        if not isinstance(team, dict): continue
        # starters + every other player list in the side dict (substitutes/bench/subs - name varies)
        seen_names = set()
        for key, lst in team.items():
            if not isinstance(lst, list): continue
            for pl in lst:
                if not isinstance(pl, dict): continue
                name = pl.get("name") or pl.get("player_name") or ""
                if not name or name in seen_names: continue
                seen_names.add(name)
                try: mins = int(pl.get("mins_played") if pl.get("mins_played") is not None else pl.get("minutes") or 0)
                except Exception: mins = 0
                g = ga.get(_player_key(name), {"goals": 0, "assists": 0})
                out.append({"name": str(name), "minutes": max(0, mins),
                            "goals": g["goals"], "assists": g["assists"],
                            "team_side": side, "position": str(pl.get("position") or ""),
                            "shirt": pl.get("shirt")})
    return out or None

def main():
    today = datetime.now(timezone.utc).date()
    past = int(os.environ.get("WINDOW_PAST_DAYS", "25"))
    fut = int(os.environ.get("WINDOW_FUTURE_DAYS", "14"))
    win_start, win_end = today - timedelta(days=past), today + timedelta(days=fut)
    print(f"Window {win_start} .. {win_end} (past={past} future={fut})")
    # 1) Build team id -> name map from /leagues/{id} (16 calls, one per league)
    id_to_name = {}
    for code, lid in COMPETITIONS.items():
        data = get(f"/leagues/{lid}")
        if data:
            for t in as_list(data.get("teams")):
                if isinstance(t, dict) and t.get("id") is not None and t.get("name"):
                    id_to_name[t["id"]] = t["name"]
        time.sleep(0.2)
    print(f"Team map: {len(id_to_name)} teams")
    # 2) Loop dates, keep only our leagues
    all_matches, skipped_non_pl, skipped_other_league = [], 0, 0
    d = win_start
    while d <= win_end:
        data = get(f"/fixtures/date/{d.isoformat()}")
        fixtures = []
        if data:
            if isinstance(data.get("data"), list): fixtures = data["data"]
            elif isinstance(data, list): fixtures = data
        for m in fixtures:
            if not isinstance(m, dict): continue
            lid = m.get("league_id")
            code = LEAGUE_BY_ID.get(lid)
            if not code:
                skipped_other_league += 1; continue
            home_name = id_to_name.get(m.get("home_id")) or m.get("home_team") or ""
            away_name = id_to_name.get(m.get("away_id")) or m.get("away_team") or ""
            # Club comps: PL team only. If name unknown, keep it and let detail resolve it below;
            # unknown-name club matches are rare - detail call will confirm.
            if code not in INTL_CODES:
                home_pl = norm(home_name) in PL_TEAMS
                away_pl = norm(away_name) in PL_TEAMS
                known = bool(home_name) and bool(away_name)
                if known and not (home_pl or away_pl):
                    skipped_non_pl += 1; continue
            all_matches.append({
                "competition": code, "league_id": lid, "id": m.get("id"),
                "date": m.get("date"), "datetime": m.get("datetime"), "kickoff_utc": m.get("kickoff_utc"),
                "status": m.get("status"), "minute": m.get("minute"),
                "home_id": m.get("home_id"), "home_team": home_name,
                "away_id": m.get("away_id"), "away_team": away_name,
                "home_score": m.get("home_score"), "away_score": m.get("away_score"),
                "league_name": m.get("league_name"), "stage": m.get("stage"),
            })
        d += timedelta(days=1)
        time.sleep(0.2)
    # dedup
    seen, dedup = set(), []
    for m in all_matches:
        if m.get("id") in seen: continue
        seen.add(m.get("id")); dedup.append(m)
    all_matches = dedup
    # 3) Resolve unknown-name club matches + enrich FT matches with players (one /fixtures/{id} call each)
    enriched = 0
    for m in all_matches:
        code = m["competition"]
        need_detail = False
        if code not in INTL_CODES and (not m.get("home_team") or not m.get("away_team")):
            need_detail = True
        status = str(m.get("status") or "")
        if status in FT:
            need_detail = True
        if not need_detail:
            continue
        detail = get(f"/fixtures/{m['id']}")
        if not detail:
            continue
        dd = unwrap_detail(detail)
        # resolve names from detail if we lacked them
        if not m.get("home_team") or not m.get("away_team"):
            hn, an = name_from_detail(dd)
            if hn: m["home_team"] = hn
            if an: m["away_team"] = an
            # after resolving, drop non-PL club matches (names were unknown at list stage)
            if code not in INTL_CODES and m.get("home_team") and m.get("away_team"):
                if norm(m["home_team"]) not in PL_TEAMS and norm(m["away_team"]) not in PL_TEAMS:
                    m["_drop"] = True
                    skipped_non_pl += 1
                    continue
        if status in FT:
            lineups = get(f"/fixtures/{m['id']}/lineups")
            events = dd.get("events") if isinstance(dd, dict) else None
            players = players_from_lineups(lineups, events) if lineups else None
            if players is None:
                print(f"  NO players for FT {m['id']} {m.get('home_team')} v {m.get('away_team')} - lineups available={lineups.get('available') if isinstance(lineups, dict) else None}")
            # bogus lineup guard: all 0' on FT with goals = placeholder lineup
            if players and sum(p.get("minutes", 0) for p in players) == 0:
                print(f"  BOGUS lineup (all 0') discarded for FT {m['id']} {m.get('home_team')} v {m.get('away_team')}")
                players = None
            if players:
                m["players"] = players; enriched += 1
        time.sleep(0.2)
    all_matches = [m for m in all_matches if not m.pop("_drop", False)]
    print(f"Kept {len(all_matches)} matches, skipped {skipped_non_pl} non-PL club games, skipped {skipped_other_league} other-league games, enriched {enriched} FT")
    if not all_matches and not OUT.exists():
        print("REFUSING to overwrite cache with empty fetch"); return
    if not all_matches:
        print("Fetch found nothing new - keeping existing cache untouched"); return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {"fetchedAt": datetime.now(timezone.utc).isoformat(), "source": "SportAPI",
               "competitions": COMPETITIONS, "matches": all_matches,
               "note": "Via /fixtures/date/{date} + /fixtures/{id} (events) + /fixtures/{id}/lineups (mins). Club comps filtered to PL teams only. No Premier League - PL is FPL direct"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    INDEX.write_text(json.dumps({"fetchedAt": payload["fetchedAt"], "matches": len(all_matches),
                                 "enriched": enriched, "file": "pl_teams_europe_cups_intl.json"}, ensure_ascii=False), encoding="utf-8")
    # v11 DAILY MERGE: merge into existing cache instead of replacing it.
    # Daily run fetches past=1..2 days + future; old matches in the cache stay
    # until they age out (>14 days old). New/updated matches overwrite by id.
    merged = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
            for om in old.get("matches", []):
                if isinstance(om, dict) and om.get("id") is not None:
                    merged[om["id"]] = om
            print(f"Loaded {len(merged)} matches from existing cache")
        except Exception as e:
            print(f"Could not read existing cache, starting fresh: {e}")
    for m in all_matches:
        merged[m["id"]] = m
    # prune: drop finished matches older than 14 days, keep all future/unfinished
    cutoff = today - timedelta(days=14)
    pruned = []
    for m in merged.values():
        d0 = parse_date(m.get("date"))
        if d0 and d0 < cutoff and str(m.get("status") or "") in FT:
            continue
        pruned.append(m)
    pruned.sort(key=lambda x: (str(x.get("date") or ""), str(x.get("id") or "")))
    print(f"Merged -> {len(pruned)} matches after prune (was {len(merged)} in merge pool)")
    all_matches = pruned

if __name__ == "__main__":
    main()
