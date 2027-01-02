import pickle
from src.ingest.discogs_client import RAW_DIR
import pandas as pd
import math
from src.wrangle.build_tables import load_tables

GRAPH_DIR = RAW_DIR.parent / "graph"

def load_bipartite():
    with open(GRAPH_DIR / "bipartite.pkl", "rb") as f:
        return pickle.load(f)
  
def personnel(B, release):
    people = set()
    for p in B.neighbors(release):
        if set(B.edges[p, release]["roles"]) != {"Songwriter"}:
            people.add(p)
    return people

def graph_candidates(B, anchor, master_of, top_k=10, method="adamic_adar"):
    anchor_people = personnel(B, anchor)

    # two hops: every release connected to one of the anchor's people
    candidates = {r for p in anchor_people for r in B.neighbors(p)}
    candidates.discard(anchor)

    scores_jaccard, scores_aa, shared_by = {}, {}, {}
    for cand in candidates:
        cand_people = personnel(B, cand)
        shared = anchor_people & cand_people
        if not shared:
            continue
        union_size = len(anchor_people) + len(cand_people) - len(shared)
        scores_jaccard[cand] = len(shared) / union_size
        scores_aa[cand] = sum(1 / math.log(B.degree(p)) for p in shared)
        shared_by[cand] = shared

    scores = scores_aa if method == "adamic_adar" else scores_jaccard

    seen_masters = {master_of.get(int(anchor[1:]))}
    top = []
    
    for cand in sorted(scores, key=lambda c: (scores_aa[c], scores_jaccard[c]), reverse=True):
        m = master_of.get(int(cand[1:]))
        if not pd.isna(m):
            if m in seen_masters:
                continue
            seen_masters.add(m)
        top.append(cand)
        if len(top) == top_k:
            break

    return [(c, scores_jaccard[c], scores_aa[c], sorted(shared_by[c])) for c in top]


if __name__ == "__main__":
    B = load_bipartite()
    releases, credits, artists = load_tables()

    master_of = dict(zip(releases["release_id"], releases["master_id"]))
    print(releases[releases["title"].str.contains("El Juicio")][["release_id", "year", "label"]])
    
    anchors = ["r6470180", "r3372754", "r17216473"]
    for anchor in anchors:
        print(f"--------{B.nodes[anchor]["title"]}--------")
        print(B.nodes[anchor]["title"], "| people:", len(personnel(B, anchor)))
        
        for method in ["jaccard", "adamic_adar"]:
            print(f"\n=== {method} ===")
            for cand, j, aa, shared in graph_candidates(B, anchor, master_of, top_k=10, method=method):
                print(f"J {j:.3f}  AA {aa:.3f}  {B.nodes[cand]['title']} ({B.nodes[cand]['year']})")