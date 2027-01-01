import pandas as pd
from sentence_transformers import SentenceTransformer
from src.ingest.discogs_client import RAW_DIR
import numpy as np

RAG_DIR = RAW_DIR.parent / "rag"

MODELS = [
    "intfloat/multilingual-e5-small"
]


QUERIES = [
    "heavy trombone salsa from the early 70s",        # your outline's done-when test
    "Afro-Cuban jazz big band with congas",
    "romantic salsa from Puerto Rico",
    "salsa romántica con trombones",                   # a Spanish query
    "Latin jazz with vibraphone and flute",
]

def encode_all(model, docs, prefix=""):
    return model.encode([prefix + d for d in docs["doc"]], batch_size=64,
                        normalize_embeddings=True, show_progress_bar=True)
    
def search(model, emb, docs, query, n=5, prefix=""):
    q = model.encode(prefix + query, normalize_embeddings=True)
    scores = emb @ q
    top = np.argsort(-scores)[:n]
    return [(round(float(scores[i]), 3), docs["doc"].iloc[i]) for i in top]

E5 = "intfloat/multilingual-e5-small"

if __name__ == "__main__":
    docs = pd.read_parquet(RAG_DIR / "docs.parquet")
    model = SentenceTransformer(E5)

    emb_path = RAG_DIR / "emb_e5.npy"
    if emb_path.exists():
        # reuse the saved vectors
        emb = np.load(emb_path)
        print("loaded embeddings:", emb.shape)
    else:
        # documents get "passage: "
        emb = encode_all(model, docs, prefix="passage: ")
        np.save(emb_path, emb)
        docs[["release_id"]].to_parquet(RAG_DIR / "emb_e5_ids.parquet", index=False)
        print("encoded and saved embeddings:", emb.shape)    # (6024, 384)

    # queries get "query: "
    for query in QUERIES:
        print(f"\nQ: {query}")
        for score, text in search(model, emb, docs, query, n=3, prefix="query: "):
            print(f"  {score}  {text[:90]}")

    # the outline's done-when check: top 5, with more of each document
    print("\n=== done-when check ===")
    for score, text in search(model, emb, docs, "heavy trombone salsa from the early 70s",
                              n=5, prefix="query: "):
        print(f"  {score}  {text[:200]}\n")

    # where do Willie Colón's early-70s records rank for that query?
    print("\n=== Colón check ===")
    q = model.encode("query: heavy trombone salsa from the early 70s", normalize_embeddings=True)
    scores = emb @ q
    ranks = (-scores).argsort().argsort()          # rank of every document (0 = best)

    colon = docs[docs["doc"].str.contains("Willie Colón") &
                 docs["doc"].str.contains(r"Year: 197[0-4]")]
    print("Colón 1970–74 records:", len(colon))
    for i in colon.index:
        print(f"  rank {ranks[i]}  score {scores[i]:.3f}  {docs['doc'][i][:250]}\n")