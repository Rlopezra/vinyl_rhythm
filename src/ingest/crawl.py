import logging
from src.ingest.discogs_client import fetch_discogs, cached_fetch, RAW_DIR
import json
from collections import deque

STATE_PATH = RAW_DIR / "crawl_state.json"   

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

SKIP_ROLE_KEYWORDS = [
    "Liner Notes", "Mastered By", "Lacquer Cut",
    "Art Direction", "Design", "Photography", "Artwork",
]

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

def iter_credits(release):
    # yield each credit in release["artists"]
    for artist in release.get("artists", ""):
        yield artist
    # yield each credit in release["extraartists"]
    for artist in release.get("extraartists", ""):
        yield artist
    # for each track in release["tracklist"]: yield each credit in track["extraartists"]
    for track in release.get("tracklist", ""):
        for artist in track.get("extraartists", ""):
            yield artist
            
def should_follow(credit):
    role = credit.get("role", "")
    for keyword in SKIP_ROLE_KEYWORDS:
        if keyword in role:
            return False
    return True

def crawl(seed_ids, max_depth):
    if STATE_PATH.exists():
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            state = json.load(f)
        queue = deque(state["queue"])
        seen = set(state["seen"])
    else:
        queue = deque((artist_id, 0) for artist_id in seed_ids)
        seen = set(seed_ids)
        
    while queue:
        artist_id, depth = queue.popleft()
        for release_id in main_release_ids(artist_id):
            release = cached_fetch("releases", release_id)
            if release is None:
                continue
            for credit in iter_credits(release):
                aid = credit.get("id")
                if depth >= max_depth or not aid:
                    continue
                if aid in seen or not should_follow(credit):
                    continue
                seen.add(aid)
                queue.append((aid, depth + 1))
        print(f"done artist {artist_id} (depth {depth}) | queue: {len(queue)} | seen: {len(seen)}")
        state = {
            "queue": list(queue),
            "seen": list(seen)
            }

        with open(STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=4)
                
    STATE_PATH.unlink(missing_ok=True)

def crawl_masters():
    release_master_ids = set()
    for path in (RAW_DIR / "releases").glob("*.json"):
        release_data = json.loads(path.read_text(encoding="utf-8"))
        master_id = release_data.get("master_id")
        if master_id:
            release_master_ids.add(master_id)
            
    print("distinct masters:", len(release_master_ids))
            
    for master_id in release_master_ids:
        cached_fetch("masters", master_id)

        
    print("done")
    

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    crawl_masters()