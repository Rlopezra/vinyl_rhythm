from src.wrangle.build_tables import load_tables
from src.wrangle.clean import ROLE_GROUP
import pandas as pd
import networkx as nx
from networkx.algorithms import bipartite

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
    print("artists:", G.number_of_nodes(), "collaborations:", G.number_of_edges())

    top = sorted(G.edges(data=True), key=lambda e: e[2]["weight"], reverse=True)[:15]
    for u, v, d in top:
        print(G.nodes[u]["name"], "—", G.nodes[v]["name"], d["weight"])