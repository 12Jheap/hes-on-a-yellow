from pathlib import Path

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data"          # model outputs the app needs; safe to publish
INTERIM = DATA / "interim"    # extracts of StatsBomb's data; never commit these
