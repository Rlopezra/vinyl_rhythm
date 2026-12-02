import json
from src.ingest.discogs_client import RAW_DIR

def load_releases():
    # loop over every .json file in RAW_DIR / "releases"
    # load each one and add it to a list
    # return the list
    releases = []  
    for path in (RAW_DIR / "releases").glob("*.json"):
        release_data = json.loads(path.read_text(encoding="utf-8"))
        releases.append(release_data)
        
    return releases

if __name__ == "__main__":
    releases = load_releases()
    master_ids = {r.get("master_id") for r in releases if r.get("master_id")}
    print("distinct masters:", len(master_ids))