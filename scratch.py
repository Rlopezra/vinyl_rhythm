from src.ingest.discogs_client import RAW_DIR
import pickle
GRAPH_DIR = RAW_DIR.parent / "graph"

with open(GRAPH_DIR / "artists.pkl", "rb") as f:
    G = pickle.load(f)
with open(GRAPH_DIR / "bipartite.pkl", "rb") as f:
    B = pickle.load(f)

from collections import defaultdict
members = defaultdict(list)
for a, cid in G.nodes(data="community_id"):
    members[cid].append(a)

for cid in sorted(members, key=lambda c: len(members[c]), reverse=True)[:12]:
    top = sorted(members[cid], key=lambda a: G.nodes[a]["eigenvector"], reverse=True)[:5]
    print(cid, len(members[cid]), [G.nodes[a]["name"] for a in top])