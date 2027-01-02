import math
import pickle
import pandas as pd
from src.ingest.discogs_client import RAW_DIR
from src.wrangle.build_tables import load_tables
from src.rag.store import get_collection

GRAPH_DIR = RAW_DIR.parent / "graph"
POOL = 50 

def load_bipartite():
    with open(GRAPH_DIR / "bipartite.pkl", "rb") as f:
        return pickle.load(f)
  
def personnel(B, release):
    people = set()
    for p in B.neighbors(release):
        if set(B.edges[p, release]["roles"]) != {"Songwriter"}:
            people.add(p)
    return people

def graph_scores(B, anchor):
    anchor_people = personnel(B, anchor)
    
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

    return scores_aa, scores_jaccard, shared_by

    
def graph_candidates(B, anchor, master_of, top_k=10, method="adamic_adar"):
    scores_aa, scores_jaccard, shared_by =  graph_scores(B, anchor)
    top = top_unique(scores_aa, anchor, master_of, top_k, tiebreak=scores_jaccard)
    return [(c, scores_jaccard[c], scores_aa[c], sorted(shared_by[c])) for c in top]
    
def vector_candidates(col, anchor, top_k=10):
    anchor_id = anchor[1:]   # "r6470180" → "6470180" (Chroma IDs are plain strings)

    got = col.get(ids=[anchor_id], include=["embeddings"])
    vec = got["embeddings"][0]

    res = col.query(query_embeddings=[vec], n_results=top_k * 3,
                    include=["metadatas", "distances"])

    scores, metas = {}, {}
    for cid, dist, meta in zip(res["ids"][0], res["distances"][0], res["metadatas"][0]):
        if cid == anchor_id:
            continue
        node = f"r{cid}"
        scores[node] = 1 - dist
        metas[node] = meta
    return scores, metas

def top_unique(scores, anchor, master_of, top_k, tiebreak=None):
    key = (lambda c: (scores[c], tiebreak[c])) if tiebreak else scores.get
    seen = {master_of.get(int(anchor[1:]))}
    top = []
    for cand in sorted(scores, key=key, reverse=True):
        m = master_of.get(int(cand[1:]))
        if not pd.isna(m):
            if m in seen:
                continue
            seen.add(m)
        top.append(cand)
        if len(top) == top_k:
            break
    return top

def minmax(scores):
    # 1. if scores is empty → return {}
    if not scores:
        return {}
    
    lo = min(scores.values())
    hi = max(scores.values())
    
    if lo == hi:
        return {key: 1.0 for key in scores}
    
    return {key: ((value - lo) / (hi - lo))  for key, value in scores.items()}

def blend(scores_by_source, weights):
    norm = {
        source: minmax(releases) for source, releases in scores_by_source.items()
    }
    releas = {release for releases in scores_by_source.values() for release in releases}
    
    fused = {}
    total_weight = weights.get("vector", 0.00) + weights.get("graph", 0.00)
    for rel in releas:
        fused[rel] = (
                (norm["graph"].get(rel, 0.0) * weights.get("graph", 0.0))
                + (norm["vector"].get(rel, 0.0) * weights.get("vector", 0.0))
            ) / total_weight
        
    return fused, norm

def hybrid(B, col, anchor, master_of, weights, top_k=10):
    # 1. graph side: full scores, then the top POOL unique candidates
    aa, jac, shared_by = graph_scores(B, anchor)
    g_pool = top_unique(aa, anchor, master_of, POOL, tiebreak=jac)
    graph = {c: aa[c] for c in g_pool}

    # 2. vector side: the top POOL unique candidates
    v_scores, metas = vector_candidates(col, anchor, top_k=POOL)
    v_pool = top_unique(v_scores, anchor, master_of, POOL)
    vector = {c: v_scores[c] for c in v_pool}

    # 3. blend, then a final dedup and top_k
    fused, norm = blend({"graph": graph, "vector": vector}, weights)
    final = top_unique(fused, anchor, master_of, top_k)

    # 4. return everything the app will need
    return [{
        "release": c,
        "score": fused[c],
        "graph": norm["graph"].get(c, 0.0),
        "vector": norm["vector"].get(c, 0.0),
        "shared": sorted(shared_by.get(c, [])),
    } for c in final]
    
if __name__ == "__main__":
    B = load_bipartite()
    releases, credits, artists = load_tables()
    master_of = dict(zip(releases["release_id"], releases["master_id"]))
    col = get_collection()

    def title(node):
        return f"{B.nodes[node]['title']} ({B.nodes[node]['year']})"

    OUT_OF_THIS_WORLD = "r6470180"
    EL_JUICIO_THIN = "r17216473"

    # 1. refactor check: should match the 5.1 results exactly
    print("=== graph only (5.1 check) ===")
    for cand, jac, aa, shared in graph_candidates(B, OUT_OF_THIS_WORLD, master_of, top_k=5):
        print(f"AA {aa:.3f}  J {jac:.3f}  {title(cand)}")

    # 2. the outline's done-when: w = 1 pure personnel, w = 0 pure sound
    for w in [1.0, 0.5, 0.0]:
        print(f"\n=== Out Of This World, graph weight {w} ===")
        results = hybrid(B, col, OUT_OF_THIS_WORLD, master_of, {"graph": w, "vector": 1 - w})
        for r in results:
            print(f"{r['score']:.2f}  G {r['graph']:.2f}  V {r['vector']:.2f}  {title(r['release'])}")

    # 3. the thin record: the graph ties everything, so the vector side should decide
    print("\n=== El Juicio (thin, Dinsa), graph weight 0.5 ===")
    for r in hybrid(B, col, EL_JUICIO_THIN, master_of, {"graph": 0.5, "vector": 0.5}):
        print(f"{r['score']:.2f}  G {r['graph']:.2f}  V {r['vector']:.2f}  {title(r['release'])}")

    # 4. the "why" for the top w = 0.5 result
    top = hybrid(B, col, OUT_OF_THIS_WORLD, master_of, {"graph": 0.5, "vector": 0.5})[0]
    names = [B.nodes[a]["name"] for a in top["shared"]]
    print(f"\nwhy {title(top['release'])}: shares {', '.join(names) or 'no musicians'}")