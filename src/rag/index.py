import pickle
import pandas as pd
from src.wrangle.build_tables import load_tables
from src.wrangle.clean import ROLE_GROUP, clean_name
from src.ingest.discogs_client import RAW_DIR
from collections import Counter
from src.graph.build_graph import ALIASES

GRAPH_DIR = RAW_DIR.parent / "graph"
RAG_DIR = RAW_DIR.parent / "rag"
CURATION_DIR = RAW_DIR.parent.parent / "data_curation"

INSTRUMENT_GROUPS = {
    "Vocals", 
    "Brass & Winds", 
    "Rhythm Section",
    "Percussion", 
    "Strings", 
    "Other Musician",
    }

INSTRUMENT_ROLES = {role for role, group in ROLE_GROUP.items() if group in INSTRUMENT_GROUPS}


SCENE_NAMES = {
    0: "Cuban and Caribbean classics: son, mambo, guaracha, bolero",
    1: "Fania circle New York salsa dura",
    2: "Puerto Rican salsa and salsa romántica, RMM circle",
    3: "Afro-Cuban jazz and mambo big band roots",
    4: "New York salsa dura, Eddie Palmieri circle",
    5: "Modern salsa and tropical pop, Marc Anthony circle",
    6: "Latin jazz and Latin soul, Mongo Santamaría circle",
    7: "Latin jazz ensemble, Tito Puente's later band",
    8: "Venezuelan salsa, Oscar D'León",
    9: "New York Latin jazz and salsa session players",
    10: "Latin American ballads and boleros",
    11: "Cuban jazz, Chucho Valdés generation",
}

GROUP_ORDER = {
    "Main": 0, 
    "Composition": 1, 
    "Vocals": 2, 
    "Brass & Winds": 3,
    "Rhythm Section": 3, 
    "Percussion": 3, 
    "Strings": 3, 
    "Other Musician": 4,
}

def load_graph_release_ids():
    with open(GRAPH_DIR / "bipartite.pkl", "rb") as f:
        B = pickle.load(f)
    return [int(n[1:]) for n, k in B.nodes(data="kind") if k == "release"]

def release_scenes(B, G):
    scenes = {}
    for node, kind in B.nodes(data="kind"):
        if kind != "release":
            continue
        cids = Counter(G.nodes[a]["community_id"] for a in B.neighbors(node))
        cid = cids.most_common(1)[0][0]
        if cid in SCENE_NAMES:
            scenes[int(node[1:])] = SCENE_NAMES[cid]
    return scenes


def load_known_for():
    df = pd.read_csv(CURATION_DIR / "artist_instruments.csv")
    df = df[df["verified"].fillna("").str.strip() != ""]
    return dict(zip(df["artist_id"], df["verified"].str.replace("; ", ", ")))


def build_personnel(credits, release_ids, known_for):
    df = credits[credits["release_id"].isin(release_ids) &
                 credits["role_group"].isin(GROUP_ORDER)].copy()
    df = df[df["name"].str.strip() != ""]
    df["order"] = df["role_group"].map(GROUP_ORDER)
    df.loc[df["role"] == "Songwriter", "order"] = 5
    df["name_clean"] = df["name"].apply(clean_name)

    grouped = (
        df.groupby(["release_id", "artist_id", "name_clean"])
        .agg(roles=("role", lambda r: sorted(set(r))), order=("order", "min"))
        .reset_index()
    )

    def person_text(row):
        text = f"{row['name_clean']} ({', '.join(row['roles'])}"
        has_instrument = any(r in INSTRUMENT_ROLES for r in row["roles"])
        known = known_for.get(ALIASES.get(row["artist_id"], row["artist_id"]))
        if known and not has_instrument and "Main Artist" in row["roles"]:
            text += f"; known for: {known}"
        return text + ")"

    grouped["text"] = grouped.apply(person_text, axis=1)

    personnel = (
        grouped.sort_values(["release_id", "order"])
        .groupby("release_id").head(15)
        .groupby("release_id")["text"].apply("; ".join)
    )
    return personnel.to_dict()

def build_doc(row, personnel_text, scene):
    parts = []
    parts.append(f"Title: {row.title}")
    
    if not pd.isna(row.year):
        parts.append(f"Year: {row.year} ({row.year // 10 * 10}s)")
        
    if scene:
        parts.append(f"Scene: {scene}")
    
    parts.append(f"Label: {row.label}")
    
    if len(row.styles) > 0:
        parts.append(f"Styles: {', '.join(list(row.styles))}")
    elif len(row.genres) > 0:
        parts.append(f"Genre: {', '.join(list(row.genres))}")

    if personnel_text:
        parts.append(f"Personnel: {personnel_text}")

    if pd.notna(row.notes) and str(row.notes).strip():
        parts.append(f"Notes: {row.notes.replace("\n", " ")[:300]}")

    if row.tracklist_text:
        parts.append(f"Tracklist: {row.tracklist_text}")
    return " | ".join(parts)
    
def write_review_file(credits, artists, thin_ids, top_n=50):
    path = CURATION_DIR / "artist_instruments.csv"
    if path.exists():
        print("review file already exists, not overwriting:", path)
        return

    c = credits.copy()
    c["artist_id"] = c["artist_id"].replace(ALIASES)
    
    mains = c[c["release_id"].isin(thin_ids) & (c["role"] == "Main Artist")]

    counts = mains.groupby("artist_id").size().sort_values(ascending=False).head(top_n)
    counts = counts.reset_index(name="thin_releases")
    counts = counts.merge(artists[["artist_id", "name_clean"]], on="artist_id", how="left")

    proposed = c[c["artist_id"].isin(counts["artist_id"]) & c["role_group"].isin(INSTRUMENT_GROUPS)]
    result = (proposed.groupby(["artist_id", "role"])
        .size()
        .reset_index(name="count")
        .sort_values(["artist_id", "count"], ascending=[True, False])
        .assign(role_count=lambda df: df["role"] + " (" + df["count"].astype(str) + ")")
        .groupby("artist_id")["role_count"]
        .agg(", ".join)
        .reset_index(name="roles")
    )

    review = counts.merge(result, on="artist_id", how="left")
    review["roles"] = review["roles"].fillna("")
    review["verified"] = ""
    review = review.rename(columns={"name_clean": "name", "roles": "proposed"})
    review = review[["artist_id", "name", "thin_releases", "proposed", "verified"]]

    CURATION_DIR.mkdir(parents=True, exist_ok=True)
    review.to_csv(path, index=False)
    print("wrote", len(review), "artists to", path)

if __name__ == "__main__":
    with open(GRAPH_DIR / "artists.pkl", "rb") as f:
        G = pickle.load(f)
    with open(GRAPH_DIR / "bipartite.pkl", "rb") as f:
        B = pickle.load(f)
    releases, credits, artists = load_tables()

    # releases to index = the graph's releases (B is already loaded, so read them from it)
    release_ids = [int(n[1:]) for n, k in B.nodes(data="kind") if k == "release"]
    graph_releases = releases[releases["release_id"].isin(release_ids)]

    # build the documents
    known_for = load_known_for()
    personnel = build_personnel(credits, release_ids, known_for)
    
    scenes = release_scenes(B, G)
    docs = {row.release_id: build_doc(row, personnel.get(row.release_id), scenes.get(row.release_id))
            for row in graph_releases.itertuples()}
    print("documents:", len(docs))

    # save
    RAG_DIR.mkdir(parents=True, exist_ok=True)
    df_docs = pd.DataFrame({"release_id": list(docs.keys()), "doc": list(docs.values())})
    df_docs.to_parquet(RAG_DIR / "docs.parquet", index=False)
    print("saved", len(df_docs), "documents")

    # --- temporary: which main artists account for the thin documents? ---
    print(personnel.get(13252923))
    print(personnel.get(10704678))
    print(releases[releases["title"].str.contains("Tranquilidad|Seguire Sin Ti", regex=True)]
          [["release_id", "title", "year"]])
    for rid in [13252923, 10704678]:
        print(personnel.get(rid))