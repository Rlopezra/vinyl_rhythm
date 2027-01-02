import random
import pandas
from src.wrangle.clean import ROLE_GROUP
from src.wrangle.build_tables import load_tables
from src.recommend.hybrid import load_bipartite

INSTRUMENT_GROUPS = {"Vocals", "Brass & Winds", "Rhythm Section",
                     "Percussion", "Strings", "Other Musician"}
PERFORMER_ROLES = {r for r, g in ROLE_GROUP.items() if g in INSTRUMENT_GROUPS}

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
        mA, mT = master_of.get(int(A[1:])), master_of.get(int(T[1:]))
        if mA is not None and mA == mT and not pd.isna(mA):
            continue                      # same album (reissue): skip
        cases.append((p, A, T))
    return cases

if __name__ == "__main__":
    B = load_bipartite()
    releases, _, _ = load_tables()
    master_of = dict(zip(releases["release_id"], releases["master_id"]))

    cases = sample_cases(B, master_of)
    print("cases:", len(cases))
    for p, A, T in cases[:5]:
        print(f"{B.nodes[p]['name']}: anchor {B.nodes[A]['title']} → target {B.nodes[T]['title']}")