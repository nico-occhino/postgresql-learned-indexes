# Task 4.3 combined DLI-best and accounting prototype

4 December 2026. **Local engineering fixture only; not a staged release or permission to run primary data.** DLI-best is on the separate pushed branch engineering/dli-best-20261127 at commit 75b23188974eaefe802a39299c4cc818401bc654; it is not an ancestor of the current CLI research branch. The histories were not merged or rewritten.

A clean pgvector source archive at revision f37c13f68b57d2c3472b2214fbcff699d6d34876 had SHA-256 83d673c3b287cddbf3879f86215f043f2c2b56c69d37b2a77504910db1ed6e56. The pinned DLI-best native overlay and the current research HNSW/IVFFlat counter overlays were applied to a disposable copy. The initial IVFFlat counter overlay refused the DLI-best variant because its reloptions and cost code differ from the earlier E1 tree. The tool now accepts either complete pinned source triple but rejects mixed profiles; it does not bypass source verification.

Built with GCC -O2 -ffp-contract=off -fPIC -shared against the isolated PostgreSQL 18 runtime. The combined vector.so SHA-256 is 43a4d391d01208e711f5d24d4f2c118c920d41ebada1b64ce0debc1be834da7a; lmi.so is cafa6fd1bacdbd0c281a677c48e9fe5f3e518636b607a07d1893bbf915ac6743; the executor-counter module is d5ff429083c73a1223eb808372421595bf020e6201f1dd24c4e2e087c777f712. A string check found no dli_reclaim_test fault-hook name; this is not a substitute for an independent release audit.

## Local checks

- The DLI-best consolidation SQL fixture from commit 75b2318 passed on a fresh PostgreSQL instance; it exercises multiple temporal publications and a consolidation known answer.
- The independent DLI-best proportional-allocation fixture passed before and after ordinary index-cleanup VACUUM on a separate fresh instance. Its before/after output SHA-256 values were 39657da6a776ffd8aef562bddb1810ffb7ff3d533d50f36ef652236e3304c3be and 40bf73504755d34d30dab5426e09e51cdd0d45ef9882217b924f5e818f8a9a19.
- On separate fresh databases using this combined binary, the counted-support HNSW and IVFFlat integration tests and the executor counter test passed. The explicitly selected 1,000-candidate filtered rerank fixture passed for HNSW, IVFFlat and temporal DLI with track_live=true, consolidation on and proportional allocation selected. The latter DLI case is buffer-only; it does not prove trained DLI-best filtered behavior.
- The source-profile unit tests reject unrecognized and mixed profiles before writing files. All test-owned servers were stopped.

The combined build has not passed the full crash/WAL, concurrent publication and recycle suites; its multi-level DLI-best and counter interaction, 100K behavior, query plans, filtered gold, runtime and full request accounting remain to be independently validated. The default strict HNSW/IVFFlat filtered top-30 failure remains open. This build cannot yet be used as evidence for the 100K gate, and no new PBS benchmark was submitted.

## Additional controlled recovery checks

A separate combined **fault-injection test build**, SHA-256 e6ca375f976ad94c3ead81a6418eecbc4912030ec0a810bd86e3ed050b9763fb, passed the existing DLI-best interrupted-consolidation and committed-WAL recovery fixture; the threshold-VACUUM fixture covering MVCC-approved deletion, preserved buffer and interrupted/committed recovery; and the proportional-allocation fixture comparing E1-off output byte for byte with the E1 reference and validating work before VACUUM and after Generic WAL recovery. The metadata-recycle fixture passed its protected-root, older-snapshot, VACUUM, REINDEX, reservation crash and rollback/split checks. The DLI-best cleanup fixture passed its five-pinned-deletion retry and exact top-30 check.

These are isolated local fixtures run with the fault hooks enabled, not the hash-identical release prototype and not exhaustive proof of correctness under all workloads. The separate release prototype above has no fault-hook string. No 100K rehearsal or PBS benchmark was run as part of these tests; all test-owned servers were stopped.
