"""Boil the raw events down to three small tables in data/interim/.

    python -m pipeline.extract

matches.parquet   one row per match, with the length of each half
players.parquet   one row per player per match: position, when they came on and went off
events.parquet    goals, fouls, cards and substitutions, with game time

These are still StatsBomb's data, so data/interim/ is kept out of the repository.
"""
import gzip
import json
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from pipeline.download import RAW
from yellow import INTERIM

CARDS = {"Yellow Card": "yellow", "Second Yellow": "second_yellow", "Red Card": "red"}


def position_group(name):
    if name == "Goalkeeper":
        return "GK"
    if "Center Back" in name:
        return "Centre-back"
    if "Back" in name:  # left/right back and wing-back
        return "Full-back"
    if "Midfield" in name and name not in ("Left Midfield", "Right Midfield"):
        return "Midfielder"
    if name in ("Left Midfield", "Right Midfield", "Left Wing", "Right Wing"):
        return "Winger"
    return "Forward"


def extract(match):
    path = RAW / "events" / f"{match['match_id']}.json.gz"
    raw = json.loads(gzip.decompress(path.read_bytes()))
    raw.sort(key=lambda e: e["index"])
    mid = match["match_id"]
    players, events, ends = {}, [], {}

    def clock(e):
        return e["minute"] + e["second"] / 60

    def add(e, kind, player=True, **extra):
        events.append(
            dict(
                match_id=mid,
                team_id=e["team"]["id"],
                player_id=e["player"]["id"] if player and "player" in e else None,
                period=e["period"],
                clock=clock(e),
                idx=e["index"],
                kind=kind,
                **extra,
            )
        )

    for e in raw:
        kind = e["type"]["name"]
        if e["period"] > 4:  # penalty shoot-out
            continue
        if kind == "Starting XI":
            for p in e["tactics"]["lineup"]:
                players[p["player"]["id"]] = dict(
                    match_id=mid,
                    team_id=e["team"]["id"],
                    player_id=p["player"]["id"],
                    player=p["player"]["name"],
                    position=p["position"]["name"],
                    starter=True,
                    on_period=1,
                    on_clock=0.0,
                )
        elif kind == "Substitution":
            sub = e["substitution"]
            add(e, "sub_off", other_id=sub["replacement"]["id"], reason=sub.get("outcome", {}).get("name"))
            players[sub["replacement"]["id"]] = dict(
                match_id=mid,
                team_id=e["team"]["id"],
                player_id=sub["replacement"]["id"],
                player=sub["replacement"]["name"],
                position=e["position"]["name"],
                starter=False,
                on_period=e["period"],
                on_clock=clock(e),
            )
        elif kind == "Player Off":
            # `permanent` marks a player who left for good without being replaced.
            if e.get("player_off", {}).get("permanent"):
                add(e, "left_pitch")
        elif kind in ("Foul Committed", "Bad Behaviour"):
            body = e.get("foul_committed" if kind == "Foul Committed" else "bad_behaviour", {})
            if kind == "Foul Committed":
                add(e, "foul")
            if "card" in body:
                add(e, CARDS[body["card"]["name"]], reason=kind)
        elif kind == "Shot":
            add(
                e,
                "goal" if e["shot"]["outcome"]["name"] == "Goal" else "shot",
                xg=e["shot"].get("statsbomb_xg"),
            )
        elif kind == "Own Goal For":
            add(e, "goal", player=False, reason="own goal")
        elif kind == "Half End":
            ends[e["period"]] = max(ends.get(e["period"], 0), clock(e))
    lineups = json.loads(gzip.decompress((RAW / "lineups" / f"{mid}.json.gz").read_bytes()))
    known_as = {q["player_id"]: q["player_nickname"] or q["player_name"] for t in lineups for q in t["lineup"]}
    for pid, row in players.items():
        # The feed doubles its apostrophes: N''Golo
        row["player"] = " ".join(known_as.get(pid, row["player"]).replace("''", "'").split())
    return dict(match, end1=ends.get(1), end2=ends.get(2)), list(players.values()), events


def main():
    matches = json.loads((RAW / "matches.json").read_text())
    with ProcessPoolExecutor() as pool:
        done = list(pool.map(extract, matches, chunksize=20))
    m = pd.DataFrame([d[0] for d in done])
    p = pd.DataFrame([r for d in done for r in d[1]])
    e = pd.DataFrame([r for d in done for r in d[2]])
    m["date"] = pd.to_datetime(m["date"])
    p["group"] = p["position"].map(position_group)
    for col in ("player_id", "other_id"):
        e[col] = e[col].astype("Int64")

    # The feed's running score must agree with the published result.
    goals = e[e.kind == "goal"].groupby(["match_id", "team_id"]).size()
    home = [goals.get((a, b), 0) for a, b in zip(m.match_id, m.home_id)]
    away = [goals.get((a, b), 0) for a, b in zip(m.match_id, m.away_id)]
    m["score_ok"] = (m.home_score == home) & (m.away_score == away)

    INTERIM.mkdir(parents=True, exist_ok=True)
    m.to_parquet(INTERIM / "matches.parquet", index=False)
    p.to_parquet(INTERIM / "players.parquet", index=False)
    e.to_parquet(INTERIM / "events.parquet", index=False)
    print(f"{len(m)} matches, {len(p)} player rows, {len(e)} events")
    print(f"scores agree with the published result in {m.score_ok.mean():.2%} of matches")


if __name__ == "__main__":
    main()
