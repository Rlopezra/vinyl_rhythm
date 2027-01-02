# Vinyl & Rhythm Lineage Explorer

> **Project Outline & Build Guide** · *Updated November 28, 2026*

An end-to-end data pipeline, collaboration graph, semantic search index, and hybrid recommender built around **New York and Puerto Rican salsa credit data from the 1950s to the 2000s** (mambo, Fania-era salsa and boogaloo, salsa romántica, and modern salsa), surfaced through an interactive Streamlit dashboard.

---

## Scope & How to Use This Guide

### Five-Decade Scope
Originally scoped to 1960s–1970s New York Latin music, the project scope was expanded on **November 28, 2026** to cover five decades so seed artists can span the genre's evolution:

- **Tito Puente** — 1950s mambo onward
- **Willie Colón** — late 1960s–1970s Fania era
- **Frankie Ruiz** — 1980s salsa romántica (Puerto Rico)
- **Marc Anthony** — 1990s onward

### Workflow
Work through the phases from top to bottom. Phases 3 and 4 can be built sequentially or in parallel once Phase 2 produces the clean Parquet tables; Phase 5 depends on both. Each phase concludes with a **Done when** milestone check. Notes marked **Correction** fix pitfalls encountered during implementation; notes marked **Scope** highlight adjustments from the five-decade expansion.

---

## Progress Tracker

| Task | Status | Notes |
| :--- | :--- | :--- |
| **1.1** Authentication & headers | ✅ Done   | Configured `DISCOGS_TOKEN` and custom `User-Agent` |
| **1.2** Rate-limited request wrapper | ✅ Done | Steady ~47 req/min in testing with zero 429s |
| **1.4** Local JSON caching layer | ✅ Done | Built ahead of Task 1.3 so crawling uses cache from day one |
| **1.3** Seed extraction / crawler | ✅ Done | Resolve the four seed artist IDs and run depth-limited BFS |
| **2.1** Building the tables | ✅ Done  | Building the artist, record release, and credits tables |
| **2.2** String normalization and cleaning | ✅ Done | Clean and normalize the messy text in the tables |
| **2.3** Checks and saving | ✅ Done   | Dropping duplicate records and verifying data quality|
| **3.1** Building the graphs | ✅ Done  | Building the graphs that will be used for the recommendation system|
| **3.2** Projection and weights | ✅ Done  | Build the artist–artist graph that connects artist that appear on the same record and how many records they share|
| **3.3** Centrality and communities | ✅ Done | Measure how central each musician is in the collaboration network group musicians into clusters|
| **4.1** Rich text document construction | ✅ Done  | Turn each release into a searchable text description of its sound, style and personnel|
| **4.2** Embedding generation| ✅ Done |  Turned each release description into a 384-number vector that captures its sound and style, so records can be searched by meaning |
| **4.3** Storring our embeddings| ✅ Done | Storing the embeddings in a ChromaDB to facilitate querying|
| **5.1** Structural graph recommender | ✅ Done    | Creating a function that returns the nearest neighbors in the graph|
| **5.2** Semanitc vector recommender | ✅ Done    | Find albums whose stored E5 vectors are closest to the anchor's in Chroma, giving "sounds alike" matches that don't depend on shared musicians|
---
| **5.3** Blending scores | ✅ Done  | Creating a new score that blends the results graph and vector results|
| **6.1** Layout and app architecture | ⏳ Next  | Set up the Streamlit app architure with three tabs|
---
## Tech Stack

| Layer | Libraries / Tools | Role |
| :--- | :--- | :--- |
| **HTTP & Config** | `requests`, `python-dotenv` | REST requests, pagination, and secret management via `.env` |
| **Wrangling & Storage** | `pandas`, `pyarrow` | Relational tables and fast Parquet serialization |
| **Graph & Network** | `networkx` | Bipartite & projected graphs, centrality, Louvain communities |
| **Embeddings** | `sentence-transformers` | Local MiniLM embeddings without external inference costs |
| **Vector Store** | `chromadb` | Persistent local vector index with metadata & year filtering |
| **Dashboard UI** | `streamlit`, `streamlit-agraph` *(or `pyvis`)* | Interactive lineage explorer, vibe search, and hybrid recommender |
| **Testing** | `pytest` | Unit tests for string normalizers, role mappers, and scorers |

---

## Repository Layout

```text
vinyl-lineage/
├── .env                          # DISCOGS_TOKEN=... (git-ignored)
├── pyproject.toml                # Managed via uv
├── uv.lock
├── data/
│   ├── raw/
│   │   ├── artists/              # Cached artist JSON snapshots
│   │   ├── releases/             # Cached release JSON snapshots
│   │   └── masters/              # Cached master JSON snapshots
│   ├── clean/                    # Clean *.parquet tables
│   └── chroma/                   # Persistent ChromaDB vector store
├── src/
│   ├── ingest/
│   │   ├── discogs_client.py     # Phase 1: Auth, session, rate limiter
│   │   └── crawl.py              # Phase 1: Seed resolution & BFS crawler
│   ├── wrangle/
│   │   └── build_tables.py       # Phase 2: Normalization & Parquet export
│   ├── graph/
│   │   └── build_graph.py        # Phase 3: Bipartite & projected graphs
│   ├── rag/
│   │   └── index.py              # Phase 4: Document builder & embeddings
│   └── recommend/
│       └── hybrid.py             # Phase 5: Graph, vector & fused scoring
├── app/
│   ├── app.py                    # Phase 6: Streamlit entry point
│   ├── resources.py              # Cached resource/data loaders
│   └── components/
│       ├── lineage_tab.py
│       ├── vibe_tab.py
│       └── recs_tab.py
└── tests/