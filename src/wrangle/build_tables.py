import json
import pandas as pd
from src.ingest.discogs_client import RAW_DIR

def first_name(items):
    if items:
        return items[0]["name"]
    return None

def is_compilation(release):
    for format in release.get("formats") or []:
        if "Compilation" in format.get("descriptions") or []:
            return True
    return False

def load_releases():
    releases = []  
    for path in (RAW_DIR / "releases").glob("*.json"):
        release_data = json.loads(path.read_text(encoding="utf-8"))
        releases.append(release_data)
        
    return releases

def load_masters():
    masters = {}
    # glob RAW_DIR / "masters" / "*.json"
    for path in (RAW_DIR / "masters").glob("*.json"):
        master_data = json.loads(path.read_text(encoding="utf-8"))
        masters[master_data["id"]] = master_data
    return masters

def best_year(release, masters):
    master_id = release.get("master_id")
    if master_id in masters and masters[master_id].get("year"):
        return masters[master_id]["year"]

    if release.get("year"):
        return release["year"]
    
    return None

def build_releases(releases, masters):
    rows = []
    for r in releases:
        rows.append({
            "release_id": r["id"],
            "master_id": r.get("master_id"),
            "title": r.get("title"),
            "year": best_year(r, masters),
            "country": r.get("country"),
            "notes": r.get("notes"),
            "genres":r.get("genres"),
            "styles": r.get("styles"),
            "label": first_name(r.get("labels")),
            "format": first_name(r.get("formats")),
            "is_compilation": is_compilation(r),
            "tracklist_text": " / ".join([track.get("title") for track in r.get("tracklist") or []]),
        })
        
    df = pd.DataFrame(rows)
    df["year"] = df["year"].astype("Int64")
    df["master_id"] = df["master_id"].astype("Int64")
    return df

if __name__ == "__main__":
    releases = load_releases()
    masters = load_masters()
    df_releases = build_releases(releases, masters)
    print(df_releases.shape)
    print(df_releases.head(10))
    
    print("compilations:", df_releases["is_compilation"].sum())
    print(df_releases["format"].value_counts().head(8))
    print((df_releases["year"] // 10 * 10).value_counts().sort_index())