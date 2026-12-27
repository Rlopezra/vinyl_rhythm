from src.wrangle.build_tables import load_tables
from src.ingest.crawl import SEED_IDS, main_release_ids
from src.ingest.discogs_client import RAW_DIR
import pandas as pd

MUSICIAN_GROUPS = {"Vocals", "Brass & Winds", "Rhythm Section",
                   "Percussion", "Strings", "Other Musician"}

releases, credits, artists = load_tables()
candidates = set(credits[credits["role_group"].isin(MUSICIAN_GROUPS)]["artist_id"])
candidates -= set(SEED_IDS)          # remove the seeds
print("depth-1 candidates:", len(candidates))

counts = {}
for i, aid in enumerate(candidates, 1):
    counts[aid] = main_release_ids(aid)
    if i % 50 == 0:
        print(f"{i}/{len(candidates)} artists listed")

# unique releases across all candidates, minus the ones already cached
all_ids = {rid for ids in counts.values() for rid in ids}
cached = {int(p.stem) for p in (RAW_DIR / "releases").glob("*.json")}
new_ids = all_ids - cached

sizes = pd.Series({aid: len(ids) for aid, ids in counts.items()})
print("total Main releases:", sizes.sum())
print("unique new releases to fetch:", len(new_ids))
print("with a cap of 30 per artist:", sizes.clip(upper=30).sum())
print(sizes.describe())
print(sizes.sort_values(ascending=False).head(10))