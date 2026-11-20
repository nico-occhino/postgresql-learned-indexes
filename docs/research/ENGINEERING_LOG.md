# DLI engineering log

## 2026-11-20 — initial static audit and DLI branch

- Confirmed the PostgreSQL static branch was clean at `4c94905742d7f33a8ff8991e0db211bea4aa1e8b` and left it unchanged. Created `feature/native-dli` from that commit.
- Read the accepted PostgreSQL 300K and 10M reports, manifests, source tree, offline fixtures and ignored raw archives. No results archive or dataset was moved into Git.
- Read Qdrant's DLI architecture, search, compaction, generation/publication and recovery specifications from its clean research worktree at `42ef487377e13a1542849f91ba6fd04b6f86a217`.
- Reanalyzed existing Qdrant and PostgreSQL raw results for 120 shared source query rows. The summary is deterministic and generated without contacting either server.
- Static comparison found the PostgreSQL exact-versus-official top-10 differences and an unresolved Qdrant router-file-hash relationship. No engine timing ratio is claimed.
- Static gap decision: no duplicate 10M campaign is currently justified. A bounded model/data provenance audit is needed only before claiming cross-engine same-weight parity.
- Verified the pre-DLI native baseline suite and four existing offline tests before changing DLI code. This is a regression floor, not a DLI pass.

### Next engineering slice

Build a separate DLI access-method identity and define a minimal relation-local format for one immutable learned level plus a WAL-backed insert buffer. Before claiming a usable dynamic index, the first code gate must prove build/scan, buffer-only and mixed routes, commit/rollback, and index-local state reopening; then proceed to concurrent writers, MVCC, VACUUM/TID reuse, REINDEX and WAL interruption tests. Do not build multi-level compaction until these gates pass.
