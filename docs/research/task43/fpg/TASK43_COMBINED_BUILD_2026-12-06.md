# F-PG combined native build and local candidate census — 6 December 2026

## Decision and scope

The author approved `hnsw.iterative_scan=strict_order` for every F-PG HNSW query before the 100K rehearsal. The dated clause in `../PREREGISTRATION_TASK43_DRAFT.md` fixes `hnsw.max_scan_tuples=100000`, `hnsw.scan_mem_multiplier=64` with `work_mem=4MB`, and IVFFlat `iterative_scan=relaxed_order`, `max_probes=32768`. The fixed raw candidate cap, exact PostgreSQL rerank, total-work estimand and fail-closed coverage gate are unchanged. The settings are now applied transaction-locally to the request, plan audit and raw-coverage audit.

This checkpoint is a **disposable 2,000-row engineering fixture**, not a 100K rehearsal, benchmark release, trained-router comparison or primary result. No 100K filtered rows were read and no PBS job was submitted.

## Combined build provenance

The source components were combined in this order on a clean pgvector 0.8.7 source archive, SHA-256 `83d673c3b287cddbf3879f86215f043f2c2b56c69d37b2a77504910db1ed6e56`:

1. pgvector `f37c13f68b57d2c3472b2214fbcff699d6d34876`.
2. The DLI-best and LMI native overlay, including `track_live`, from PostgreSQL branch `engineering/dli-best-20261127`, commit `75b23188974eaefe802a39299c4cc818401bc654`. This branch is separate from the CLI research branch; no histories were merged or rewritten.
3. HNSW and IVFFlat scan-local counter overlays and the executor counter from `research/cli-postgresql-20261128`, commit `14fbaf462992bb9267bb26627d2f8f0448f2b8b3`. Both overlay scripts verified their pinned input-file hashes before changing the disposable pgvector tree.

The runtime was copied from the local PostgreSQL 18.6 installation. The copy received the rebuilt extensions, while a separate `initdb` data directory and Unix-socket directory were created. PostgreSQL listened only on that socket. GCC compiled with `-O2 -ffp-contract=off -fPIC -shared`; the loaded SQL versions were vector 0.8.7, lmi 0.1 and dli 0.12. The [machine-readable build manifest](../../TASK43_COMBINED_BUILD_2026-12-06.json) records every component pin and library hash:

| Library | SHA-256 |
| --- | --- |
| `vector.so` | `6cf5395392d6e959b5785a7f4a0b9d0f1c49686721b40af19c22397938538791` |
| `lmi.so` | `2573a4472b9b3774ef0a9844fa2885924201978fb498b82ee49cf240068705ea` |
| `task43_counter.so` | `1fe7ac927ee079c3a22fe6e42220cfd765998fe41e6ddef38d06730c36ea7064` |

The earlier single-branch attempt and its exact `hnsw.trace_scored` and `track_live` failures remain in `../../TASK43_CANDIDATE_CENSUS_2026-12-05.json`. The combined build resolved those two fixture failures. It does not imply the complete DLI-best crash, concurrent maintenance or 100K gates passed at this new binary hash.

## Fixture and checks

Fresh databases held the same 2,000 deterministic nonzero `halfvec(3)` rows. The single query was `[1,0.2,0.1]`. `task43_candidate_count_fixture.py` refused a larger relation, required the named `t_idx` Index Scan under `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`, and recorded actual raw rows under the fixed cap. The [census JSON](../../TASK43_CANDIDATE_CENSUS_2026-12-06.json) contains all 15 plans and counts; SHA-256 `ea618c9dd8054a9672359dd17e39fdc01e60212763712075057603d9e0a0fe75`. HNSW iterative-off at ef 80 returned 80 rows; HNSW strict-order, IVFFlat relaxed-order, E1 and DLI-best filled the caps of 1,000, 1,000 and 1,200 at s=1, 0.3 and 0.1 respectively.

The formerly skipped `tests.test_task43_filtered_request.NativeCandidatePath` ran on its own fresh database and **passed (1 test)**. A separate [four-arm SQL fixture](../../../../native/dli/experiments/task43_four_arm_fixture.py) then required each named plan, an exact sequential filtered oracle, top-30 equality and index-plus-rerank work reconciliation. All four passed at `s=0.3` with 1,000 raw candidates. Its [derived JSON](../../TASK43_FILTERED_REQUEST_2K_2026-12-06.json), SHA-256 `185fe72acf899493ae944ccdd093f43876f57304fb03ea8a7e2e8f0798495f08`, records the actual scores; those small-fixture counts are not benchmark measurements. The focused offline suite ran 11 tests with 1 native skip when no server was configured; the native test pass above was run separately with the disposable server.

Both DLI indexes here were **build-only buffers**. No trained level publication, consolidation, VACUUM cleanup or later-update behavior was exercised. In particular, equal E1 and DLI-best raw counts on this fixture are not evidence of equivalent routing on a real stream.

The private server was stopped, its data directory, socket and runtime copy were removed, and the original installation's `vector.so` remained SHA-256 `7d0be7cb97dc9e098a6e8cd252e3a0a1d8c3d528f130e0c40d1fd7553e344add` before and after the exercise.

## Remaining release gate

The F-PG 100K runner is not complete: native temporal E1/DLI-best maintenance and the shared-plan filtered gold, per-query coverage and named-plan validation have not been joined into one executable driver. The existing `task43_filter_100k_draft.pbs` fails closed when that driver is absent. `../../TASK43_FEASIBILITY_INPUT_PINS.json` lists the W1/W2 smoke-plan and corpus hashes, but no immutable stage or resource projection has been sealed. A stage built from the manifest above, complete rehearsal script and verified input hashes must be sent to the author for review. **Submission requires separate authorisation.** M-PG base-memory and D-PG two-node gates remain after F-PG.
