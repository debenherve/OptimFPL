# scripts/fetch_pl_teams_intl.py
# SportAPI ONLY - for everything except PL itself (PL stays direct FPL API in app)
# Run ONCE A DAY via GitHub Action, e.g. 06:00 UTC
# Pulls: all matches where a PL team was involved + all internationals
# For finished matches: minutes / goals / assists PER PLAYER
# Writes: cache/pl_teams_europe_cups_intl.json + cache/index.json
# App reads: https://debenherve.github.io/OptimFPL/cache/pl_teams_europe_cups_intl.json
# In PUBLIC repo OptimFPL (Legal + cache), alongside PrivacyPolicy.html

import os, json, datetime, urllib.request, urllib.parse

SPORTAPI_KEY = os.environ.get("SPORTAPI_KEY", "")
BASE = "https://api.sportapi.ai"  # check docs for exact base - /football/...
# SportAPI docs: https://sportapi.ai/docs - Free: 1000/day, 7000/month, all endpoints + all leagues

OUT_DIR = "cache"
os.makedirs(OUT_DIR, exist_ok=True)

# 20 PL teams 2026 - names must match SportAPI team names as close as possible
# We match with normalize (lowercase, no accents) + contains, so "Man City" matches "Manchester City"
PL_TEAMS = [
    "Arsenal", "Aston Villa", "Bournemouth", "Brentford", "Brighton",
    "Chelsea", "Crystal Palace", "Everton", "Fulham", "Leeds",
    "Liverpool", "Man City", "Manchester City", "Man Utd", "Manchester United",
    "Newcastle", "Nottingham Forest", "Nottm Forest", "Sunderland",
    "Tottenham", "West Ham", "Wolves", "Wolverhampton", "Burnley",
]

# Competitions to pull - use SportAPI league IDs from GET /football/leagues
# Put the real IDs here after first run of list_leagues (see below).
# Example placeholders - replace with real IDs from your SportAPI account:
COMPETITIONS = {
    # Europe - PL teams involved
    "UCL": 0,   # Champions League
    "UEL": 0,   # Europa League
    "UECL": 0,  # Conference League
    # Cups - PL teams involved
    "FAC": 0,   # FA Cup
    "EFL": 0,   # EFL Cup / Carabao Cup
    # Internationals - ALL games, app filters by playerName later
    "UNL": 0,   # UEFA Nations League
    "WCQ": 0,   # World Cup Qualifiers Europe
    "EURO": 0,  # Euro
    "FRIENDLY": 0,  # International Friendlies
}

def normalize(s):
    import unicodedata, re
    n = unicodedata.normalize("NFD", (s or "").lower())
    n = "".join(c for c in n if unicodedata.category(c) != "Mn")
    return n.strip()

def is_pl_team(team_name):
    n = normalize(team_name)
    for pl in PL_TEAMS:
        if normalize(pl) in n or n in normalize(pl):
            return True
    # Handle short names: "City" alone is ambiguous, skip - we use full names above
    return False

def sportapi_get(path, params=None):
    params = params or {}
    params["api_key"] = SPORTAPI_KEY
    qs = urllib.parse.urlencode(params)
    url = f"{BASE}{path}?{qs}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

def get_matches_for_competition(league_id, date_from, date_to):
    # SportAPI: GET /football/matches?league={id}&date_from=...&date_to=...
    # Adjust param names to docs - this is the shape, check docs for exact names
    try:
        data = sportapi_get("/football/matches", {"league": league_id, "date_from": date_from, "date_to": date_to})
        # API returns {"matches": [...]} or list - handle both
        if isinstance(data, list):
            return data
        return data.get("matches", data.get("data", []))
    except Exception as e:
        print(f"  matches failed league {league_id}: {e}")
        return []

def get_players_for_match(match_id):
    # SportAPI: GET /football/matches/{id}/players -> per-player minutes / goals / assists
    # Also try /lineups if players endpoint differs - check docs
    try:
        data = sportapi_get(f"/football/matches/{match_id}/players", {})
        if isinstance(data, list):
            return data
        return data.get("players", data.get("data", []))
    except Exception as e:
        print(f"  players failed match {match_id}: {e}")
        return []

def to_player(p):
    # Map SportAPI player -> your RecentMatch player shape
    # Field names vary - check one real response and adjust keys here ONLY
    # SportAPI gives: player.name, team.name, statistics.minutes / goals / assists OR stats.*
    player = p.get("player", p) or {}
    stats = p.get("statistics", p.get("stats", {})) or {}
    # stats may be list - take first
    if isinstance(stats, list) and stats:
        stats = stats[0]
    return {
        "playerName": player.get("name", p.get("name", "")),
        "team": p.get("team", {}).get("name", "") if isinstance(p.get("team"), dict) else p.get("team", ""),
        "minutes": int(stats.get("minutes", stats.get("minutes_played", 0)) or 0),
        "goals": int(stats.get("goals", 0) or 0),
        "assists": int(stats.get("assists", 0) or 0),
        "isStarter": bool(stats.get("is_starter", p.get("is_starter", False))),
    }

def main():
    today = datetime.date.today()
    yesterday = today - datetime.timedelta(days=1)
    # Pull yesterday (finished) + today (for late games) - once a day at 06:00 covers yesterday fully
    date_from = yesterday.isoformat()
    date_to = today.isoformat()
    print(f"Pulling {date_from} to {date_to} - once a day")

    all_matches = []
    calls = 0

    for label, league_id in COMPETITIONS.items():
        if not league_id:
            print(f"SKIP {label}: no league_id yet - run list_leagues first, see below")
            continue
        print(f"Competition {label} (id={league_id})")
        matches = get_matches_for_competition(league_id, date_from, date_to)
        calls += 1
        for m in matches:
            # m shape: home_team / away_team / home_score / away_score / status / date
            home = (m.get("home_team", {}) or {}).get("name", m.get("homeTeam", ""))
            away = (m.get("away_team", {}) or {}).get("name", m.get("awayTeam", ""))
            status = (m.get("status", "") or "").lower()
            is_finished = status in ("finished", "ft", "fulltime", "full_time", "completed", "ended")
            is_pl_game = is_pl_team(home) or is_pl_team(away)
            is_intl = label in ("UNL", "WCQ", "EURO", "FRIENDLY")

            # KEEP rule:
            # - Europe / Cups: only if PL team involved
            # - Internationals: keep ALL, app filters by playerName (PL players on intl duty)
            if not is_pl_game and not is_intl:
                continue

            match_id = m.get("id", m.get("match_id"))
            players = []
            if is_finished and match_id:
                # ONLY for finished games: 1 extra call per match for minutes / G / A
                raw_players = get_players_for_match(match_id)
                calls += 1
                players = [to_player(p) for p in raw_players if to_player(p)["playerName"]]
                # For PL-team games, you can filter players to PL-team players only to keep file small
                # For internationals, keep ALL players - app will match by playerName to your FPL squad
                print(f"  {home} vs {away} - finished - {len(players)} players with minutes/G/A")

            all_matches.append({
                "competition": label,
                "date": m.get("date", m.get("utcDate", date_from))[:10],
                "homeTeam": home,
                "awayTeam": away,
                "homeScore": m.get("home_score", (m.get("score", {}) or {}).get("home")),
                "awayScore": m.get("away_score", (m.get("score", {}) or {}).get("away")),
                "status": m.get("status", ""),
                "isPlTeamGame": is_pl_game,
                "isInternational": is_intl,
                "players": players,  # [] if not finished yet - app shows no badge, not 0'
            })

    print(f"Total API calls this run: {calls} - well under 1000/day, ~{calls*30}/month under 7000/month")
    out = {
        "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source": "sportapi-once-a-day",
        "date_from": date_from,
        "date_to": date_to,
        "matches": all_matches,
    }
    path = os.path.join(OUT_DIR, "pl_teams_europe_cups_intl.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"Wrote {path} - {len(all_matches)} matches")

    # Index for app freshness check
    with open(os.path.join(OUT_DIR, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"fetchedAt": out["fetchedAt"], "files": ["pl_teams_europe_cups_intl.json"]}, f, indent=2)

if __name__ == "__main__":
    main()
