# PostgreSQL learned-index architecture map

This map describes the current repository and the planned DLI boundary. “Planned” items are not yet implemented.

```mermaid
flowchart TB
  subgraph Existing[Existing PostgreSQL 18 database]
    SQL[SQL ORDER BY vector cosine]
    Planner[PostgreSQL planner]
    AM[pgvector / research index AM]
    Heap[(Heap pages + MVCC tuple versions)]
    Buf[Shared buffers + buffer locks]
    WAL[WAL + recovery]
    SQL --> Planner --> AM
    AM -->|heap TIDs| Heap
    AM --> Buf
    Buf --> WAL
    Heap -->|visibility and predicates| SQL
  end

  subgraph Current[Current benchmarked methods]
    Exact[Exact SQL sequential scan]
    IVF[pgvector IVFFlat]
    HNSW[pgvector HNSW]
    LMI[Research static LMI over pgvector IVF page format]
  end

  subgraph Future[Planned isolated DLI AM]
    Manifest[Versioned index-local generation manifest]
    Levels[Immutable learned levels and postings]
    Buffer[WAL-backed mutable insertion buffer]
    Maintenance[Explicit offline replacement build]
    Manifest --> Levels
    Manifest --> Buffer
    Maintenance -->|private build then catalog swap| Manifest
  end

  Planner --> Exact
  Planner --> IVF
  Planner --> HNSW
  Planner --> LMI
  Planner -.future separate AM.-> Manifest
```

## Component ownership

| Concern | Current owner | DLI requirement |
|---|---|---|
| SQL semantics and query planning | PostgreSQL parser/planner, pgvector operator/opclass | Same cosine ordering operator family; verify the actual `Index Scan` path and avoid accidental exact fallback in ANN timing. |
| Vector heap values | PostgreSQL heap relation | Immutable row versions and snapshots remain truth; no second row-visibility database. |
| Search routing | Static LMI model or pgvector IVF/HNSW | DLI routes independently within each active immutable level and includes the entire mutable buffer. |
| Index data and tuple locations | pgvector IVF index pages for LMI/IVF; pgvector HNSW pages for HNSW | DLI-specific index pages bind model bytes, postings, buffer and TID locations under a generation descriptor. |
| Mutation synchronization | PostgreSQL index AM call ordering plus AM locks | DLI buffer append concurrency and update/version routing need explicit lock-order and failure tests. |
| Visibility and cleanup | Executor snapshot checks; VACUUM dead-TID callback | Continue using heap TIDs and `ambulkdelete`; test old snapshots and TID reuse. |
| Durability | PostgreSQL relation storage and WAL; current LMI model pages use Generic WAL | All page changes WAL-logged. Digest checks are not publication/recovery semantics. |
| Publication | PostgreSQL catalog/index lifecycle | First DLI compaction uses private replacement build and supported index swap; no in-place update. |
| Benchmark truth | Exact SQL on same stored representation and snapshot; SISAP official reference retained separately | Exact query path cannot use ANN; report cross-reference disagreement separately. |
| Research artifacts | tracked manifests/docs + ignored raw per-query data | Every run pins code, data, model, query split, configs, machine and artifact checksums. |
```

## Current source trail

- `native/lmi/lmi.c`: Stage 1 standalone handler that clones pgvector IVFFlat callbacks and guards the supported build.
- `native/lmi/fork/apply_overlay.py`: applies the static-LMI changes to a clean pinned pgvector 0.8.7 source tree.
- `native/lmi/fork/lmi_router.h`: model decoding, index-local model loading and validation primitives.
- `native/lmi/STATIC_LMI.md`: static LMI page layout, callback reuse and the verified-but-bounded lifecycle evidence.
- `native/lmi/tests/run_wsl.sh`, `tests/matrix.json`: executable native fixture and explicit pass/untested matrix.
- `docs/research/DLI_ARCHITECTURE.md`: proposed separate DLI architecture and phase gates.
- `docs/research/adr/0001-isolate-dli-relation-generation.md`: accepted prototype boundary decision.

## Repository status

At this checkpoint, the DLI architecture files are design artifacts. No DLI access method, buffer, hierarchy manifest or compaction implementation exists in this PostgreSQL repository yet.
