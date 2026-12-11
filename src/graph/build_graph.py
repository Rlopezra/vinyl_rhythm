from src.wrangle.build_tables import load_tables
import pandas as pd
import networkx as nx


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
    print("nodes:", B.number_of_nodes(), "edges:", B.number_of_edges())

    kinds = nx.get_node_attributes(B, "kind")
    bad = [(u, v) for u, v in B.edges() if kinds[u] == kinds[v]]
    print("edges linking the same kind:", len(bad))   # must be 0

    n_releases = sum(1 for n, k in kinds.items() if k == "release")
    n_artists = sum(1 for n, k in kinds.items() if k == "artist")
    print("releases:", n_releases, "artists:", n_artists)

    # artists on the most releases
    artist_nodes = [n for n, k in kinds.items() if k == "artist"]
    top = sorted(artist_nodes, key=B.degree, reverse=True)[:15]
    for n in top:
        print(B.nodes[n]["name"], B.degree(n))