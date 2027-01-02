import random
import pandas as pd
from src.wrangle.build_tables import load_tables
from src.wrangle.clean import ROLE_GROUP
from src.rag.store import get_collection
from src.recommend.hybrid import load_bipartite, hybrid_pools, hybrid_rank

INSTRUMENT_GROUPS = {"Vocals", "Brass & Winds", "Rhythm Section",
                     "Percussion", "Strings", "Other Musician"}
PERFORMER_ROLES = {r for r, g in ROLE_GROUP.items() if g in INSTRUMENT_GROUPS}
WEIGHTS = [round(w * 0.1, 1) for w in range(11)]  

def sample_cases(B, master_of, n=200, seed=42):
    rng = random.Random(seed)

    # sidemen: artists on 3–50 releases, credited as performers (not main artist) on them
    sidemen = []
    for a, kind in B.nodes(data="kind"):
        if kind != "artist" or not (3 <= B.degree(a) <= 50):
            continue
        perf = [r for r in B.neighbors(a)
                if PERFORMER_ROLES & set(B.edges[a, r]["roles"])
                and "Main Artist" not in B.edges[a, r]["roles"]]
        if len(perf) >= 2:
            sidemen.append((a, perf))

    cases = []
    
    while len(cases) < n:
        p, perf = rng.choice(sidemen)
        A, T = rng.sample(perf, 2)
        if B.nodes[A]["title"].strip().lower() == B.nodes[T]["title"].strip().lower():
            continue                      # same title: almost certainly the same album
        mA, mT = master_of.get(int(A[1:])), master_of.get(int(T[1:]))
        if not pd.isna(mA) and not pd.isna(mT) and mA == mT:
            continue                      # same album (reissue): skip
        cases.append((p, A, T))
    return cases

def evaluate(B, col, master_of, cases, top_k=10):
    hits = {w: 0 for w in WEIGHTS}
    for p, A, T in cases:
        saved = dict(B.edges[p, T])
        B.remove_edge(p, T)
        try:
            graph, vector, _ = hybrid_pools(B, col, A, master_of)
        finally:
            B.add_edge(p, T, **saved)

        for w in WEIGHTS:
            top, _, _ = hybrid_rank(graph, vector, {"graph": w, "vector": 1 - w}, A, master_of, top_k)
            if T in top:
                hits[w] += 1

    return {w: hits[w] / len(cases) for w in WEIGHTS}

if __name__ == "__main__":
    B = load_bipartite()
    releases, _, _ = load_tables()
    master_of = dict(zip(releases["release_id"], releases["master_id"]))
    col = get_collection()

    cases = sample_cases(B, master_of)
    print("cases:", len(cases))

    results = evaluate(B, col, master_of, cases)

    n_releases = sum(1 for _, k in B.nodes(data="kind") if k == "release")
    print(f"\nrandom baseline hit@10: {10 / (n_releases - 1):.3%}")
    for w, rate in results.items():
        print(f"w = {w:.1f}  hit@10 = {rate:.1%}")