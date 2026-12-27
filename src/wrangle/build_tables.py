import json
import pandas as pd
from src.ingest.discogs_client import RAW_DIR
from src.wrangle.clean import split_roles, clean_name, ROLE_GROUP

def first_name(items):
    if items:
        return items[0]["name"]
    return None

def is_compilation(release):
    for format in (release.get("formats") or []):
        if "Compilation" in (format.get("descriptions") or []):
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

def build_credits(releases):
    rows = []
    for r in releases:
        for artist in r["artists"]:
            rows.append({
                "release_id": r["id"],
                "artist_id": artist.get("id", ""),
                "name": artist.get("name", ""),
                "role_raw": artist.get("role") or "Main Artist",
                "scope": "album" ,
                "track_position": "None"
            })
            
        for extra_artist in r.get("extraartists", ""):
            rows.append({
                "release_id": r["id"],
                "artist_id": extra_artist.get("id", ""),
                "name": extra_artist.get("name", ""),
                "role_raw": extra_artist.get("role", ""),
                "scope":"album" ,
                "track_position": "None"
            })
            
        for track in r.get("tracklist", ""):
            for ex_artist in track.get("extraartists", ""):
                rows.append({
                    "release_id": r["id"],
                    "artist_id": ex_artist.get("id", ""),
                    "name": ex_artist.get("name", ""),
                    "role_raw": ex_artist.get("role", ""),
                    "scope": "track" ,
                    "track_position": track.get("position", "")
                })
    df = pd.DataFrame(rows)
    df = df[df["artist_id"].notna() & (df["artist_id"] != 0)]
    
    return df.reset_index(drop=True)

def build_artists(df_credits):
    df_filtered = df_credits[df_credits["artist_id"].notna() & (df_credits["artist_id"] != 0)]
    df_filtered = df_filtered[["artist_id", "name"]] 
    df_filtered = df_filtered.drop_duplicates(subset="artist_id").reset_index(drop=True)
    
    return df_filtered

def load_tables():
    CLEAN_DIR = RAW_DIR.parent / "clean"

    releases = pd.read_parquet(CLEAN_DIR / "releases.parquet")
    credits = pd.read_parquet(CLEAN_DIR / "credits.parquet")
    artists = pd.read_parquet(CLEAN_DIR / "artists.parquet")
    
    return releases, credits, artists

if __name__ == "__main__":
    releases = load_releases()
    masters = load_masters()
    df_releases = build_releases(releases, masters)
    df_credits = build_credits(releases)
    df_credits["role"] = df_credits["role_raw"].apply(split_roles)
    df_credits = df_credits.explode("role")                
    df_credits["role_group"] = df_credits["role"].map(ROLE_GROUP).fillna("Other")
    
    df_artists = build_artists(df_credits)
    df_artists["name_clean"] = df_artists["name"].apply(clean_name)
    
    
    print("Releases")
    print(df_releases.shape)
    print(df_releases.head(10))
    
    print("compilations:", df_releases["is_compilation"].sum())
    print(df_releases["format"].value_counts().head(8))
    print((df_releases["year"] // 10 * 10).value_counts().sort_index())
    
    print("Credits")
    print(df_credits.shape)
    print(df_credits.head(10))
    print(df_credits["role"].value_counts().head(30))
    print(df_credits["role_group"].value_counts())
    before = len(df_credits)
    df_credits = df_credits.drop_duplicates().reset_index(drop=True)
    print("duplicate credits removed:", before - len(df_credits))
    # every credit points to a release that exists
    assert df_credits["release_id"].isin(df_releases["release_id"]).all()
    # no credit without an artist
    assert df_credits["artist_id"].notna().all()
    # every credited artist is in the artists table
    assert df_credits["artist_id"].isin(df_artists["artist_id"]).all()
    # years are either unknown or plausible
    assert df_releases["year"].dropna().between(1900, 2026).all()
    print("all sanity checks passed")

    print("Artists")
    print(df_artists.shape)
    print(df_artists["artist_id"].is_unique)
    print(df_artists[df_artists["name"].str.contains(r"\(\d+\)$")].head())
    
    CLEAN_DIR = RAW_DIR.parent / "clean"
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    df_releases.to_parquet(CLEAN_DIR / "releases.parquet", index=False)
    df_credits.to_parquet(CLEAN_DIR / "credits.parquet", index=False)
    df_artists.to_parquet(CLEAN_DIR / "artists.parquet", index=False)
    
    
    import time
    start = time.time()
    releases, credits, artists = load_tables()
    print(f"loaded in {time.time() - start:.2f}s")
    print(releases.shape, credits.shape, artists.shape)
    print(artists.head())