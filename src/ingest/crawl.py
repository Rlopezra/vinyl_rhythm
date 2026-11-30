import logging
from src.ingest.discogs_client import fetch_discogs, cached_fetch, RAW_DIR
import json

SEED_IDS = {
    # The musicians themselves
    19594: "Tito Puente",
    29812: "Willie Colón",
    405854: "Frankie Ruiz",
    21581: "Marc Anthony",
    # Their orchestras: separate Discogs artist IDs for the same bandleaders
    402077: "Tito Puente And His Orchestra",
    4469331: "Willie Colon Y Su Orquesta",
    2965104: "Frankie Ruiz Y Su Orquesta",
}


def main_release_ids(artist_id):
    cache_path = RAW_DIR/ "artist_releases"/f"{artist_id}.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))
    
    release_ids = []
    
    url = f"/artists/{artist_id}/releases"
    params = {"per_page": 100}
    
    while url:
        data = fetch_discogs(url, params)
        if data is None:
            break
        
        for r in data.get("releases", []):
            #Too avoid nesting my if statemetnts
            if r.get("role") != "Main":
                continue

            rel_type = r.get("type")
            if rel_type == "master":
                release_id = r.get("main_release")
            elif rel_type == "release":
                release_id = r.get("id")
            else:
                continue

            if release_id is not None:
                release_ids.append(release_id)
                
        url = data["pagination"]["urls"].get("next")
        params = None
        
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(release_ids, ensure_ascii=False), encoding="utf-8")
                
    return release_ids



if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    release = cached_fetch("releases", 31514132)   # E S Y, from Tito Puente's list
    print(release.keys())
    print()
    print("ARTISTS:", release.get("artists"))
    print()
    print("EXTRAARTISTS:", release.get("extraartists"))
    print()
    for t in release.get("tracklist", []):
        print("TRACK", t.get("position"), t.get("title"), "→", t.get("extraartists"))