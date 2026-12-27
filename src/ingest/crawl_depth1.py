import logging
from src.ingest.crawl import main_release_ids, crawl_masters
from src.ingest.discogs_client import cached_fetch
from src.wrangle.build_tables import load_tables
from src.ingest.crawl import SEED_IDS

MUSICIAN_GROUPS = {"Vocals", "Brass & Winds", "Rhythm Section",
                   "Percussion", "Strings", "Other Musician"}

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    releases, credits, artists = load_tables()
    candidates = set(credits[credits["role_group"].isin(MUSICIAN_GROUPS)]["artist_id"])
    candidates -= set(SEED_IDS)

    for i, aid in enumerate(sorted(candidates), 1):
        for rid in main_release_ids(aid):      # from the cache, no requests
            cached_fetch("releases", rid)      # skips any release already saved
        print(f"artist {i}/{len(candidates)} done")

    crawl_masters()                            # masters for the new releases too
    print("depth-1 crawl complete")