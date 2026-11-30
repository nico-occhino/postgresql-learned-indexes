# ADR 0001: isolate DLI from static LMI and bind state to the index generation

- **Status:** accepted; the v0.1 buffer prototype implements the boundary, with broader lifecycle proof pending.
- **Date:** 2026-11-20.
- **Context:** the static LMI delegates most callbacks and on-disk list structures to pinned pgvector IVFFlat. A DLI adds a mutable buffer and immutable learned levels whose routing models, postings and TID namespaces must advance as one recoverable generation. Altering the current LMI's meaning would jeopardize accepted static indexes and measurement reproducibility.

## Decision

1. Register DLI as a separate PostgreSQL access method and keep current `lmi`, pgvector IVFFlat and HNSW behavior unchanged.
2. Give DLI its own versioned on-disk format and relation-local generation manifest. The registry is a build-time input only; query and insert paths load the immutable bytes owned by the index relation.
3. Initially support one learned level plus one WAL-backed mutable insertion buffer. Delay multiple levels and compaction until buffer semantics pass lifecycle tests.
4. Use heap TIDs and PostgreSQL snapshots as the visibility authority. Do not store a parallel logical visibility map or custom MVCC truth.
5. Do not mutate active learned pages in place. First compaction uses an explicit replacement build and PostgreSQL catalog/index swap under write-blocking maintenance.
6. Fail closed on model/manifest/posting generation mismatch. Do not use a silent exact-search fallback to hide corruption or a failed route.
7. Keep any optional model cache disabled in correctness runs until its key includes the full physical relation generation and a test proves invalidation across rebuild/restart.

## Consequences

- Extra callback and storage code is required instead of depending on private IVFFlat page structs for DLI.
- Initial maintenance is offline and will block table writes; this trades availability for a much smaller publication/recovery state space.
- Unreachable pages after aborted multi-page construction may require later cleanup, but the published root must remain valid.
- TID liveness and dead-entry cleanup still follow `ambulkdelete` and PostgreSQL vacuum rules; DLI levels are immutable in model/posting identity, not necessarily free of dead heap versions.
- The design does not promise concurrent index builds, automatic background compaction, crash-safe in-place generation mutation or cross-level probability calibration.

## Rejected alternatives

- **Extend current LMI's list count with an unversioned “buffer bucket.”** It conflates learned buckets and buffer membership, changes static index semantics, and does not version a multi-level model/posting set.
- **Keep the mutable buffer only in backend memory.** It loses committed inserts on backend exit and cannot satisfy restart or WAL contracts.
- **Use an ordinary sidecar model/postings file.** PostgreSQL's index catalog, WAL and relation recovery do not atomically publish a sidecar file with index pages.
- **Overwrite level pages during compaction and then update a checksum.** A checksum detects some mismatches but cannot protect concurrent readers, WAL replay or interrupted multi-page publication.
- **Build the new level online first.** Qdrant's research specifications themselves leave update-proxy/COW coordination and durable hierarchy publication unresolved; PostgreSQL must first pass a write-blocking replacement build.

## Revisit when

Change this ADR only after a reproducible test demonstrates a correctness need that the chosen isolated format cannot meet, or after a separate benchmark proves the offline write-lock cost is unacceptable and supplies a tested publication protocol.
