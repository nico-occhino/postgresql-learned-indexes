# F-PG trained DLI-best publication gate — 6 December 2026

**PASS for a disposable 6K correctness fixture; 100K rehearsal remains blocked.** This gate exercises a genuinely trained level, rather than the build-only buffers used in the earlier 2K candidate census. It does not choose a benchmark setting or produce performance evidence.

## Runtime provenance

PostgreSQL 18.6 and pgvector 0.8.7 ran in a fresh Unix-socket-only cluster. A copy of the isolated PostgreSQL runtime was used; its original `vector.so` stayed SHA-256 `7d0be7cb97dc9e098a6e8cd252e3a0a1d8c3d528f130e0c40d1fd7553e344add` before and after the test. The copied runtime was compiled with GCC 15.2.0-16ubuntu1 from pgvector commit `f37c13f68b57d2c3472b2214fbcff699d6d34876`, the DLI-best native overlay from `75b23188974eaefe802a39299c4cc818401bc654`, and the scan-counter overlays on this branch. The overlay scripts checked the accepted source profiles. Compilation used `-O2 -ffp-contract=off -fPIC -shared` for `vector.so`; the SQL extension versions loaded were vector 0.8.7, lmi 0.1 and dli 0.12. The runtime copy was not installed globally.

| Disposable library | SHA-256 |
| --- | --- |
| `vector.so` | `a9726abf0bb2cbe74f8473a5e95a3f671a676cabfa8d488b31855e3396432fe7` |
| `lmi.so` | `fbdf5f1130413605dcac25f4a10d824947ba7003077e5ec8982d2ed3033859c8` |
| `task43_counter.so` | `1fe7ac927ee079c3a22fe6e42220cfd765998fe41e6ddef38d06730c36ea7064` |

These are **new local build hashes**, not the earlier accepted combined-build hashes in `../../TASK43_COMBINED_BUILD_2026-12-06.json`. Source revisions and loaded extension versions are pinned, but binary identity with that earlier build is not established. This fixture validates the binary above only; the eventual rehearsal stage must identify and gate its own binaries. No debug-hook name was found in the copied `vector.so` string check.

## Fixture and result

The source was a checked 6,000-row prefix of the stored Float16 CLIP-768 corpus; its prefix SHA-256 is `5d9a5bd0f22f6f65a26e4f0cedc9eb92428ef4fbc0cb6e985f288a8032cfd8cf`. The disposable heap had `id`, `halfvec(768)`, and two integer payload columns. The DLI index used `temporal=true`, `recycle_postings=true`, `track_live=true`; `dli.temporal_consolidate=on`. A real buffer capacity of 5,000 caused one trained publication and left 1,000 entries in the active buffer. The status moved from generation 1, zero levels to generation 2, one level. The trained event recorded model SHA-256 `d1ac08c0446a8aba4f733f848a62ffefb6b195e02666a5a5c6959997015fc66b`; the controller required training and model evidence and verified heap live-ID hash and posting count before allowing the query.

With `dli.temporal_allocation=proportional` and a 6,000-slot budget, `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` showed a named **Index Scan on `temporal_idx`**. Its top-30 IDs matched a separately executed exact PostgreSQL cosine query ordered by `(distance,id)`. The [publication evidence](../../TASK43_TRAINED_PUBLICATION_6K_2026-12-06.json) has SHA-256 `f79c608198118e23543cb86080485153969b090b193a5295d1e164d37dd2d69d`.

The disposable server was then stopped with `pg_ctl -m immediate` and restarted. Its committed generation remained 2; 6,000 heap IDs and 6,000 non-tombstoned postings were present; the named DLI Index Scan again returned the exact same top-30 IDs. The [recovery evidence](../../TASK43_TRAINED_RECOVERY_6K_2026-12-06.json) has SHA-256 `a640bf363c6817ef6bbb62865223162a7ac756e529f22d3e92a439e72c909a54`. Both scripts are in `native/dli/experiments/`. The private server was stopped and its cluster, socket and runtime copy were removed after the evidence was saved.

## Limits and next gate

One trained level and one committed crash recovery passed. Consolidation did not fire, there were no deletes, no concurrent readers, no crash *during* publication, and no W1/W2 shared-plan replay. The successful 6K all-candidate query does not prove fixed-cap candidate coverage at 100K, the filtered G1 contract or runtime feasibility. Next, run the E1 and DLI-best controllers through both shared 100K validation prefixes, verify every consumed input hash, payload and filtered gold, then add HNSW/IVFFlat, named plans, counters and high-work coverage. Seal the stage only after those gates pass; a timing segment and the 100K rehearsal each need separate authorisation.
