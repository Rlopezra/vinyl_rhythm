import pickle
import pandas as pd
from src.wrangle.build_tables import load_tables
from src.wrangle.clean import clean_name
from src.ingest.discogs_client import RAW_DIR
from collections import Counter


GRAPH_DIR = RAW_DIR.parent / "graph"
RAG_DIR = RAW_DIR.parent / "rag"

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

GROUP_ORDER = {"Main": 0, "Composition": 1, "Vocals": 2, "Brass & Winds": 3,
               "Rhythm Section": 3, "Percussion": 3, "Strings": 3, "Other Musician": 4}

def build_personnel(credits, release_ids):
    filtered_df = credits[(credits["release_id"].isin(release_ids)) & (credits["role_group"].isin(GROUP_ORDER))]
    filtered_df["order"] = credits["role_group"].map(GROUP_ORDER)
    filtered_df.loc[filtered_df["role"] == "Songwriter", "order"] = 5
    filtered_df["name_clean"] = filtered_df["name"].apply(clean_name)
    grouped_df = filtered_df.groupby(["release_id", "name_clean"]).agg(roles=("role", lambda r: sorted(set(r))), order=("order", "min")).reset_index()
    grouped_df["text"] = grouped_df.apply(lambda row: f"{row["name_clean"]} ({', '.join(row["roles"])})", axis=1)
    personnel = (grouped_df.sort_values(by=["release_id", "order"]).groupby("release_id").head(15).groupby("release_id")["text"].apply("; ".join))
    return personnel.to_dict()

def build_doc(row, personnel_text, scene):
    parts = []
    parts.append(f"Title: {row.title}")
    
    if not pd.isna(row.year):
        parts.append(f"Year: {row.year} ({row.year // 10 * 10}s)")
        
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
    
if __name__ == "__main__":
    with open(GRAPH_DIR / "artists.pkl", "rb") as f:
        G = pickle.load(f)
    with open(GRAPH_DIR / "bipartite.pkl", "rb") as f:
        B = pickle.load(f)
    releases, credits, artists = load_tables()
    release_ids = load_graph_release_ids()
    print("releases to index:", len(release_ids))

    personnel = build_personnel(credits, release_ids)
    print("with personnel:", len(personnel))
    print(personnel.get(6470180))
    
    graph_releases = releases[releases["release_id"].isin(release_ids)]
    
    scenes = release_scenes(B, G)
    
    docs = {row.release_id: build_doc(row, personnel.get(row.release_id), scenes.get(row.release_id))
            for row in graph_releases.itertuples()}
    print("documents:", len(docs))
    for rid in list(docs)[:5]:
        print(docs[rid])
        print()

    no_styles = sum(1 for row in graph_releases.itertuples() if len(row.styles) == 0)
    main_only = sum(1 for rid in release_ids if personnel.get(rid, "").count(";") == 0)
    print("no styles:", no_styles, "| only one person credited:", main_only, "of", len(release_ids))
    
    RAG_DIR.mkdir(parents=True, exist_ok=True)
    df_docs = pd.DataFrame({"release_id": list(docs.keys()), "doc": list(docs.values())})
    df_docs.to_parquet(RAG_DIR / "docs.parquet", index=False)
    print("saved", len(df_docs), "documents")