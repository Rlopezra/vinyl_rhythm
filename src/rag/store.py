import json
import chromadb
import numpy as np
import pandas as pd
import pickle
from src.wrangle.build_tables import load_tables
from src.rag.index import release_scenes, GRAPH_DIR
from src.ingest.discogs_client import RAW_DIR
from sentence_transformers import SentenceTransformer

RAG_DIR = RAW_DIR.parent / "rag"
CHROMA_DIR = RAW_DIR.parent / "chroma"
COLLECTION = "vinyl_releases"
E5 = "intfloat/multilingual-e5-small"

def get_collection():
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return client.get_or_create_collection(
        name=COLLECTION,
        configuration={"hnsw": {"space": "cosine"}},
        embedding_function=None,
    )

def load_links(release_ids):
    links = {}
    for rid in release_ids:
        path = RAW_DIR / "releases" / f"{rid}.json"
        if not path.exists():
            continue
        r = json.loads(path.read_text(encoding="utf-8"))
        images = (r.get("images") or [])
        links[rid] = {
            "cover_url": images[0].get("uri", "") if images else "",
            "page_url": r.get("uri", ""),
        }
    return links

def build_metadata(releases, release_ids, scenes, links):
    rel = releases.set_index("release_id")
    metas = []
    for rid in release_ids:
        row = rel.loc[rid]
        m = {"release_id": int(rid), "title": row["title"]}
        if not pd.isna(row["year"]):
            m["year"] = int(row["year"])
            m["decade"] = int(row["year"]) // 10 * 10
        if row["label"]:
            m["label"] = row["label"]
        if rid in scenes:
            m["scene"] = scenes[rid]
        m.update(links.get(rid, {}))
        metas.append(m)
    return metas

def search(col, model, text, n=5, where=None):
    q = model.encode("query: " + text, normalize_embeddings=True)
    res = col.query(
        query_embeddings=[q.tolist()],
        n_results=n,
        where=where,
        include=["metadatas", "distances"],
    )
    hits = []
    for meta, dist in zip(res["metadatas"][0], res["distances"][0]):
        hits.append((round(1 - dist, 3), meta["title"], meta.get("year"), meta.get("scene")))
    return hits


if __name__ == "__main__":
    col = get_collection()

    docs = pd.read_parquet(RAG_DIR / "docs.parquet")
    ids = pd.read_parquet(RAG_DIR / "emb_e5_ids.parquet")["release_id"].tolist()
    emb = np.load(RAG_DIR / "emb_e5.npy")

    # the vectors and the documents must be in the same order
    assert ids == docs["release_id"].tolist(), "vectors and documents are out of order"

    releases, credits, artists = load_tables()
    with open(GRAPH_DIR / "bipartite.pkl", "rb") as f:
        B = pickle.load(f)
    with open(GRAPH_DIR / "artists.pkl", "rb") as f:
        G = pickle.load(f)

    scenes = release_scenes(B, G)
    links = load_links(ids)
    metas = build_metadata(releases, ids, scenes, links)

    BATCH = 1000
    for start in range(0, len(ids), BATCH):
        end = start + BATCH
        col.upsert(
            ids=[str(r) for r in ids[start:end]],
            embeddings=emb[start:end].tolist(),
            documents=docs["doc"].iloc[start:end].tolist(),
            metadatas=metas[start:end],
        )
    print("items in collection:", col.count())
    print(col.get(ids=[str(ids[0])], include=["metadatas"]))

    model = SentenceTransformer(E5)

    # 1. the same query as before: does Chroma give the same top 5 as NumPy?
    print("=== done-when query ===")
    for hit in search(col, model, "heavy trombone salsa from the early 70s"):
        print(" ", hit)

    # 2. a metadata filter: the same query, but only 1970–1974
    print("\n=== filtered to 1970–1974 ===")
    early_70s = {"$and": [{"year": {"$gte": 1970}}, {"year": {"$lte": 1974}}]}
    for hit in search(col, model, "heavy trombone salsa", where=early_70s):
        print(" ", hit)