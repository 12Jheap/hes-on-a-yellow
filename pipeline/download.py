"""Download StatsBomb open data (matches, events and line-ups) into data/raw as gzipped JSON.

    python -m pipeline.download

About 1.1 GB compressed. Safe to interrupt and re-run: files already on disk are skipped.
"""
import gzip
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data/"
RAW = Path(os.environ.get("YELLOW_RAW_DIR", Path(__file__).parents[1] / "data" / "raw"))
# Start of the 2015/16 season. This is what the brief means by "2015 onwards".
FIRST_DATE = "2015-07-01"


def _get(session, path, tries=5):
    for attempt in range(tries):
        try:
            r = session.get(BASE + path, timeout=60)
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if attempt == tries - 1:
                raise
            time.sleep(2**attempt)


def fetch_matches(session):
    """One flat list of matches, from FIRST_DATE on, with competition details attached."""
    comps = json.loads(_get(session, "competitions.json"))
    out = []
    for c in comps:
        for m in json.loads(_get(session, f"matches/{c['competition_id']}/{c['season_id']}.json")):
            if m["match_date"] < FIRST_DATE:
                continue
            out.append(
                dict(
                    match_id=m["match_id"],
                    date=m["match_date"],
                    competition=c["competition_name"],
                    season=c["season_name"],
                    gender=c["competition_gender"],
                    international=c["competition_international"],
                    home_id=m["home_team"]["home_team_id"],
                    home=m["home_team"]["home_team_name"],
                    away_id=m["away_team"]["away_team_id"],
                    away=m["away_team"]["away_team_name"],
                    home_score=m["home_score"],
                    away_score=m["away_score"],
                    stage=m["competition_stage"]["name"],
                )
            )
    return sorted(out, key=lambda m: (m["date"], m["match_id"]))


def main():
    for kind in ("events", "lineups"):
        (RAW / kind).mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=16))
    matches = fetch_matches(session)
    (RAW / "matches.json").write_text(json.dumps(matches))
    todo = [(kind, m["match_id"]) for kind in ("lineups", "events") for m in matches
            if not (RAW / kind / f"{m['match_id']}.json.gz").exists()]
    print(f"{len(matches)} matches, {len(todo)} files still to download", flush=True)

    def one(job):
        kind, match_id = job
        body = _get(session, f"{kind}/{match_id}.json")
        json.loads(body)  # refuse to save a truncated file
        path = RAW / kind / f"{match_id}.json.gz"
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(gzip.compress(body, 3))
        tmp.rename(path)

    with ThreadPoolExecutor(12) as pool:
        for i, _ in enumerate(pool.map(one, todo), 1):
            if i % 500 == 0:
                print(f"  {i}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()
