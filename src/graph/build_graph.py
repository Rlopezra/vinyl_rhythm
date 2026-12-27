from src.wrangle.build_tables import load_tables
from src.wrangle.clean import ROLE_GROUP
import pandas as pd
import networkx as nx
from networkx.algorithms import bipartite
import pickle
from src.ingest.discogs_client import RAW_DIR

GRAPH_DIR = RAW_DIR.parent / "graph"

INCLUDE_COMPILATIONS = False
LATIN_ONLY = True

EDGE_GROUPS = {
    "Main", "Vocals", "Brass & Winds", "Rhythm Section",
    "Percussion", "Strings", "Other Musician",
    "Composition", 
}
# excluded: "Non-musical" (artwork, liner notes) and "Other" (unmapped one-off roles)

# Merging the records of these artsits with their orchesta to their main id
ALIASES = {
    # Tito Puente's ensembles → Tito Puente
    402077: 19594,     # Tito Puente And His Orchestra
    862153: 19594,     # Tito Puente & His Latin Ensemble
    392761: 19594,     # Tito Puente & His Conjunto
    3284370: 19594,    # Tito Puente Band
    # Other seeds' orchestras
    4469331: 29812,    # Willie Colon Y Su Orquesta → Willie Colón
    2965104: 405854,   # Frankie Ruiz Y Su Orquesta → Frankie Ruiz
    # Same person, several Discogs entries
    1776582: 2218992,  # Tite Curet Alonso → Catalino Curet Alonso
    3554733: 2218992,  # Curet Alonso → Catalino Curet Alonso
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
        releases[["release_id", "is_compilation", "genres"]],
        on="release_id",
        how="left",
    )
    if not INCLUDE_COMPILATIONS:
        merged = merged[~merged["is_compilation"]]
        
    if LATIN_ONLY:
        merged = merged[merged["genres"].apply(lambda g: "Latin" in list(g))]
        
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

    print(artists[artists["name_clean"].str.contains("Curet|Tito Puente", regex=True)])
    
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

    # --- Check 1: size and structure ---
    print("bipartite:", B.number_of_nodes(), "nodes,", B.number_of_edges(), "edges")
    print("artists:", G.number_of_nodes(), "collaborations:", G.number_of_edges())
    print("isolates:", nx.number_of_isolates(G))

    components = sorted(nx.connected_components(G), key=len, reverse=True)
    giant = components[0]
    print("components:", len(components), "| largest 5:", [len(c) for c in components[:5]])
    print(f"largest component: {len(giant) / G.number_of_nodes():.1%} of artists")

    SEEDS = {"a19594", "a29812", "a405854", "a21581"}
    for s in SEEDS:
        print(" ", G.nodes[s]["name"], "in largest component:", s in giant)

    # --- Centrality ---
    degree = nx.degree_centrality(G)
    eigen_giant = nx.eigenvector_centrality(G.subgraph(giant), weight="weight", max_iter=1000)
    eigen = {a: eigen_giant.get(a, 0.0) for a in G}       # 0 for artists outside the largest component
    between = nx.betweenness_centrality(G, k=500, seed=42)

    def top_n(scores, n=15, skip=()):
        ranked = sorted(scores, key=scores.get, reverse=True)
        return [(G.nodes[a]["name"], round(scores[a], 3)) for a in ranked if a not in skip][:n]

    # --- Check 2: who is central ---
    print("\ndegree, no seeds:", top_n(degree, skip=SEEDS))
    print("\neigenvector, no seeds:", top_n(eigen, skip=SEEDS))
    print("\nbetweenness, no seeds:", top_n(between, skip=SEEDS))

    # --- Communities ---
    communities = nx.community.louvain_communities(G, weight="weight", seed=42)
    ordered = sorted(communities, key=len, reverse=True)

    # --- Check 3: does each community look like an era? ---
    print("\ncommunities:", len(ordered))
    for i, c in enumerate(ordered[:10]):
        top = sorted(c, key=lambda a: eigen[a], reverse=True)[:5]
        rels = {r for a in c for r in B.neighbors(a)}
        years = [B.nodes[r]["year"] for r in rels if B.nodes[r]["year"]]
        median = pd.Series(years).median() if years else None
        print(i, len(c), "median year:", median, [G.nodes[a]["name"] for a in top])

    for s in SEEDS:
        cid = next(i for i, c in enumerate(ordered) if s in c)
        print(" ", G.nodes[s]["name"], "is in community", cid)

    # --- Check 4: bridges, with the seeds they link and their roles ---
    def describe(artist_id):
        name = G.nodes[artist_id]["name"]
        seeds = [G.nodes[s]["name"] for s in SEEDS if G.has_edge(artist_id, s)]
        roles = sorted({r for rel in B.neighbors(artist_id) for r in B.edges[artist_id, rel]["roles"]})
        print(f"  {name}: links to {seeds} | roles: {roles[:6]}")

    print("\ntop bridges:")
    ranked = sorted(between, key=between.get, reverse=True)
    for a in [a for a in ranked if a not in SEEDS][:10]:
        describe(a)

    # --- Store results on the graph and save ---
    nx.set_node_attributes(G, degree, "degree")
    nx.set_node_attributes(G, eigen, "eigenvector")
    nx.set_node_attributes(G, between, "betweenness")
    
    community_id = {a: i for i, c in enumerate(ordered) for a in c}
    nx.set_node_attributes(G, community_id, "community_id")

    GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    with open(GRAPH_DIR / "artists.pkl", "wb") as f:
        pickle.dump(G, f)
    with open(GRAPH_DIR / "bipartite.pkl", "wb") as f:
        pickle.dump(B, f)
    print("\nsaved graphs to", GRAPH_DIR)