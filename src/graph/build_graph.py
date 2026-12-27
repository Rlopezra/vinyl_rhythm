from src.wrangle.build_tables import load_tables
from src.wrangle.clean import ROLE_GROUP
import pandas as pd
import networkx as nx
from networkx.algorithms import bipartite
import pickle
from src.ingest.discogs_client import RAW_DIR

GRAPH_DIR = RAW_DIR.parent / "graph"

INCLUDE_COMPILATIONS = False

EDGE_GROUPS = {
    "Main", "Vocals", "Brass & Winds", "Rhythm Section",
    "Percussion", "Strings", "Other Musician",
    "Composition", "Production",
}
# excluded: "Non-musical" (artwork, liner notes) and "Other" (unmapped one-off roles)

# Merging the records of these artsits with their orchesta to their main id
ALIASES = {
    402077: 19594,     # Tito Puente And His Orchestra → Tito Puente
    4469331: 29812,    # Willie Colon Y Su Orquesta → Willie Colón
    2965104: 405854,   # Frankie Ruiz Y Su Orquesta → Frankie Ruiz
}

GROUP_WEIGHT = {
    "Main": 1.0,
    "Composition": 0.9,
    "Vocals": 0.8,
    "Brass & Winds": 0.8,
    "Rhythm Section": 0.8,
    "Percussion": 0.8,
    "Strings": 0.8,
    "Other Musician": 0.6,
    "Production": 0.5,
}
DEFAULT_WEIGHT = 0.5

ROLE_TO_WEIGHT = {
    role: GROUP_WEIGHT[group]
    for role, group in ROLE_GROUP.items()
    if group in GROUP_WEIGHT
}

def edge_credits(credits, releases):
    merged = credits.merge(
        releases[["release_id", "is_compilation"]],
        on="release_id",
        how="left",
    )
    if not INCLUDE_COMPILATIONS:
        merged = merged[~merged["is_compilation"]]

    merged = merged[merged["role_group"].isin(EDGE_GROUPS)]
    merged["artist_id"] = merged["artist_id"].replace(ALIASES)

    return merged.reset_index(drop=True)
        
def build_bipartite(pairs, releases, artists):
    B = nx.Graph()
    
    #releases
    used_releases = releases[releases["release_id"].isin(pairs["release_id"])]
    for row in used_releases.itertuples():
        year = None if pd.isna(row.year) else int(row.year)
        B.add_node(f"r{row.release_id}", kind="release", title=row.title,
                   year=year, styles=list(row.styles))
        
    #artists
    used_artists = artists[artists["artist_id"].isin(pairs["artist_id"])]
    for row in used_artists.itertuples():
        B.add_node(f"a{row.artist_id}", kind="artist", name=row.name_clean)

    # pairs
    for row in pairs.itertuples():
        B.add_edge(f"a{row.artist_id}", f"r{row.release_id}",
                   roles=row.roles, n_credits=row.n_credits)
    return B

def set_edge_weights(B, default_weight=0):
    for u, v, data in B.edges(data=True):
        roles = data.get("roles")
        
        data["weight"] = max(
                        (ROLE_TO_WEIGHT.get(role, default_weight) for role in roles),
                        default=default_weight,
                    ) if roles else default_weight
            
def project_artists(B):
    artist_nodes = [n for n, k in nx.get_node_attributes(B, "kind").items() if k == "artist"]
    
    return bipartite.weighted_projected_graph(B, artist_nodes)

if __name__ == "__main__":
    releases, credits, artists = load_tables()

    edges = edge_credits(credits, releases)
    
    pairs = (
        edges.groupby(["artist_id", "release_id"])
        .agg(
            roles=("role", lambda r: sorted(set(r))),
            n_credits=("role", "size"),
        )
        .reset_index()
    )
    
    B = build_bipartite(pairs, releases, artists)
    set_edge_weights(B)
               
    G = project_artists(B)
    degree = nx.degree_centrality(G)
    eigen = nx.eigenvector_centrality(G, weight="weight", max_iter=1000)
    SEEDS = {"a19594", "a29812", "a405854", "a21581"}
    between = nx.betweenness_centrality(G)
    communities = nx.community.louvain_communities(G, weight="weight", seed=42)
    
    nx.set_node_attributes(G, degree, "degree")
    nx.set_node_attributes(G, eigen, "eigenvector")
    nx.set_node_attributes(G, between, "betweenness")

    ordered = sorted(communities, key=len, reverse=True)
    community_id = {a: i for i, c in enumerate(ordered) for a in c}
    nx.set_node_attributes(G, community_id, "community_id")

    GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    with open(GRAPH_DIR / "artists.pkl", "wb") as f:
        pickle.dump(G, f)
    with open(GRAPH_DIR / "bipartite.pkl", "wb") as f:
        pickle.dump(B, f)
        
    with open(GRAPH_DIR / "artists.pkl", "rb") as f:
        G2 = pickle.load(f)
    print(G2.number_of_nodes(), G2.number_of_edges(), G2.nodes["a19594"]["community_id"])