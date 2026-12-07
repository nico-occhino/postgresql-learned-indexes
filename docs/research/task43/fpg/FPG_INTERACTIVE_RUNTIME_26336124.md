# Interactive combined-runtime gate — 26336124

**PASS for the manual runtime and native engineering fixtures.** One interactive PBS session was used (1 of the 3 authorised); 8 CPUs, 96 GB, 100 GB scratch, 4 h ceiling. It ran on hildor4, elapsed 00:12:44, exit 0. No primary rows were read. This session is not counted as a batch retry. The server was stopped before checksums and the evidence was made read-only.

## Verified steps and disclosed corrections

PostgreSQL 18.6 compiled and installed inside the pinned R3 Ubuntu image. The prior header failure is confirmed: pg_config reports `include/postgresql/server`, `lib/postgresql` and `share/postgresql` relative to the installed prefix. The old hard-coded paths were wrong. The corrected recipe obtains every header/library/share location from that installation's `pg_config`, and builds pgvector using `make PG_CONFIG=<prefix>/bin/pg_config`, with generic OPTFLAGS and `-ffp-contract=off`.

During the same live session, placing extra native OBJS after the PGXS include caused missing object prerequisites at link time. Moving the objects into the original assignment before PGXS resolved it. No new batch job was spent discovering this. The combined binary retains the pinned DLI-best allocation declarations and native source; it adds CLI/C-CLI and only the centroid hidden=0 inference branch from the current CLI router header. The base-header hash guard refuses another source profile. Native source and build flags are pinned by the next batch stage.

The first streamed fixture could not import `native.dli.train_router`, because its temporary source bundle included only the experiment subtree. The complete tracked native source bundle fixed that packaging defect. Copying executable trees with metadata preservation produced permission warnings on the interactive storage, and a no-mode-preservation copy was not executable. Archive-based relocation preserved modes and passed the relocated pg_config/header check. Both failed diagnostic steps are disclosed in the JSON receipt; the original logs are retained. The final package uses tar, not those copy commands.

## Native checks

- PostgreSQL loaded vector 0.8.7, lmi 0.1, dli 0.12 and cli 0.2. HNSW/IVFFlat/CLI trace GUCs were registered.
- All four 2K arms (E1, DLI-best, HNSW strict_order, IVFFlat relaxed_order) matched independent exact filtered top-30 SQL and passed named Index Scan and index-plus-rerank reconciliation.
- CLI entropy and CLI-I imbalance DEDRIFT fixtures published generation 2 and passed native argmax and exact-order checks.
- C-CLI growth-only DEDRIFT published generation 3; invalid non-unit centroids were rejected.
- The three-batch synthetic W1/W2 stream passed 96 measured requests, 48 high-work coverage checks, eligibility and counter reconciliation. W2 deletes and trained temporal publication were exercised.
- Archive relocation returned the new prefix's actual server-header directory and found postgres.h.

These are engineering checks, not a complete lifecycle/crash/concurrency gate or a 100K rehearsal. Existing crash/MVCC evidence is not silently attributed to this new binary. No engine superiority claim follows.

The trainer uses the already admitted CLI Python/wheels: NumPy 2.2.6, Torch 2.7.1+cpu, FAISS 1.11.0, Psycopg 3.2.13. Pip check passed. Only Python and wheels were used from that earlier bundle; no old PostgreSQL binary entered the new runtime. The exact wheel hashes are archived.

| Manual native library | SHA-256 |
| --- | --- |
| vector.so | `9cf5bbcbe636a136a53234ed961ca4269d1c5dba62e9982e7ff7f0808a1690cf` |
| lmi.so | `fc537e9d8981b0e1cd71c1bfb1380e95424702fa96832bd2b1d46863e299dc00` |
| task43_counter.so | `9aee1a1fe83bda53032dca349e97b5889de0a2417ca3198dc6102855859bca0d` |

The receipt is `../../FPG_INTERACTIVE_RUNTIME_26336124.json`, SHA-256 `163cd7232fb53c1977c679237d6a88be6e2b9d6ccdf024cf950c281c27c5c4ad`. Archive: `$ROOT/a10-20261202/interactive-runtime-26336124/`; verified `SHA256SUMS` SHA-256 `7d257b0df05558bb916dd9586a77c4e98a2d3e7926146dbf9bd84b332786656e`. Manual runtime archive hash `72e0f66ba74bbb9f36f9a155bf91011c99983430c64bc7b7744610fc28678eed`; trainer archive hash `01989fc1d5294c5b4abbc78f450f909d6b57298495b5942bc05d51c26a4391f0`. Every archive remains on MetaCentrum. The manual runtime is reference evidence only; subsequent jobs use the verified batch-build output.

## Sealed batch build after manual pass

Pushed recipe `fb0db9ac9fdb05e249953897623414184f9cbed3`; stage `$ROOT/a10-20261202/fpg-verified-build-fb0db9a/`; input-manifest SHA-256 `d5015c76c947295be9dcd82e87bebaa372fabe7c0848a54036a85b0e16e5cbab`. All 11 checksums passed before submission from that stage. Build job `26336463.pbs-m1.metacentrum.cz`, 8 CPUs, 96 GB, 40 GB scratch, 1 h. Outcome pending. The author authorises up to two batch retries for this newly interactively validated build; old failure history is retained, not relabelled. Native source inputs remain the pinned pgvector and DLI-best components plus the explicit CLI archive.
