# M-PG evaluation startup recovery — 7 December 2026

## Handoff and ownership

The source checkout and GitHub both pointed at 88d5e5837e6303016d1042f1d84b420b67529ef3,
with no content changes or staged files. Claude's sessions remained open.
Codex therefore uses an isolated linked worktree on branch
`fix/mpg-eval-recovery-20261207`; the active research checkout, its watcher,
and all existing jobs/stages are left untouched. No Qdrant file is modified.
The author explicitly requested diagnosis, documentation and fixed reruns.

## Verified failure evidence

| Arm | Job | Exit | Walltime | Archived files verified |
| --- | --- | --- | --- | --- |
| E1 | 26367089 | 1 | 00:01:10 | 6/6 |
| HNSW | 26367091 | 1 | 00:01:08 | 6/6 |
| CLI | 26367092 | 1 | 00:01:02 | 6/6 |
| C-CLI | 26367093 | 1 | 00:00:28 | 6/6 |
| IVFFlat | 26367094 | 1 | 00:00:36 | 6/6 |

All five created output directories, started PostgreSQL, then failed at
`run_memory_eval.py:126` in source 7b8c617:
`RuntimeError: memory cgroup of this process not found`.
This corrects the earlier statement that four failed before output creation.
No evaluation pass or usable B measurement was produced. Servers were stopped.
The immutable archives remain under
`$ROOT/a10-20261202/mpg-eval-<arm>-k<knob>-<job>.pbs-m1.metacentrum.cz/`.

| Job | SHA256SUMS SHA-256 |
| --- | --- |
| 26367089 | 2c62d87e643c018196014ce7a4d8a77d4805c2c6ee9f69097cdef7baaaadc5fc |
| 26367091 | 847b9e14259cf65532fb19622c643b10bb81ee10296e2b3ed071cc1d61e2ce69 |
| 26367092 | 8fd477607ef91b5a6f3c61ab7cb0014a917bbebc786a566af0bfa394570d35b5 |
| 26367093 | f735ba9f5c72776eee573e5daadeadcd4728d79147f5fdb518d91a91c4523d7a |
| 26367094 | 453e26f6b3ac2ea9f0ad797832b6162ffee8ca04032c3732b8b213880c7c9467 |

DLI-best 26367090 was still queued (scheduler exit field -18), not a completed
failure, at the recovery audit. It is not cancelled, modified or duplicated.
Its outcome must be checked before deciding whether it needs a rerun.

## Cause and repair

The evaluation discovered its memory controller only after entering the image,
using the host-style `/proc/self/cgroup` → `/sys/fs/cgroup` mapping. The job
script did not explicitly expose that directory. All five containers could
not resolve their controller at those locations. The logs do not establish
the precise mount/namespace layout on each historical host.

The repair resolves the current process's controller on the host and walks to
the nearest ancestor with the requested PBS memory limit. It verifies memory
plus swap semantics, binds **only that directory read-only** into the container,
and verifies filesystem identity (device/inode), cgroup version and limits again
inside. A proof mismatch fails before snapshot restore/server startup. The
evaluator uses that verified directory; it never substitutes host RAM or summed
RSS. Full-memory jobs verify 96 GiB; future capped jobs verify their exact
requested budget. A sampling-thread read failure now aborts rather than leaving
apparently valid zero peaks.

No native extension, model, snapshot, knob, panel, oracle, cache protocol,
latency estimator, B/F definition or budget formula changes. This is accounting
plumbing and fail-closed error handling, not a scientific design amendment.
The existing runtime hashes remain applicable.

## Verification before retry

- All Task 4.3 tests: 138 run, 129 passed, 9 skipped. Skips require disposable
  native/runtime fixtures not attached to this test invocation.
- New cgroup tests cover v1/v2 discovery, job-ancestor selection, wrong-directory
  identity, wrong request/swap limits, missing controllers and failed sampling.
- Both evaluation scripts pass `bash -n`; Python modules compile.
- A tiny synthetic controller fixture passed in the actual pinned R3 container:
  a read-only bind retained device/inode identity, readable counters and the cap.
  This is a container-binding check, not PBS enforcement evidence or a B result.
- Actual PBS binding/accounting and query consistency must still pass in the
  corrected E1 canary before releasing the other failed-arm reruns.

## Submission policy

Use a new checksummed stage from a pushed repair commit and preserve the failed
stages. Run one corrected E1 full-memory evaluation first (8 CPUs, 96 GB, 4 h).
If its binding, sampling, archive and three-pass consistency gates pass, submit
the other four failed arms with their unchanged knobs: HNSW 30, CLI 10000,
C-CLI 5000 and IVFFlat 8. E1 stays at 20000. Record every retry/job ID.
Keep the queued DLI-best job and the running CLI/C-CLI timing jobs untouched.
No capped evaluation or budget claim follows until all required base
measurements are complete and independently verified.

## Recovery checkpoint

## M-PG repair validated; five failed evaluations resubmitted

**E1 canary 26374185 PASS:** exit 0, 00:01:18. Independent admission checked 12/12 archive files, the host/container accounting proof, 96-GiB limit, nonzero memory samples, server shutdown and all 192 query-pass results (zero inconsistent). Receipt: MPG_EVAL_ADMISSION_26374185.json; SHA256SUMS SHA-256 `fc912696f6847ec058476450f69219c0119eb8cc87ffd98e54d8eb13fd48fa37`. This is engineering admission, not released memory-performance evidence.

**Remaining recorded reruns submitted after that admission:** HNSW 26374328 (rerun of 26367091, knob 30), CLI 26374329 (26367092, 10000), C-CLI 26374330 (26367093, 5000), IVFFlat 26374331 (26367094, 8). Same pushed repair source b52f515 and sealed stage `$ROOT/a10-20261202/mpg-eval-recovery-b52f515/`; all 13 input hashes checked for each submission. Resources unchanged: 8 CPUs, 96 GB, 100 GB scratch, 4 h each. Their outcomes are pending. Full mapping and stage hash: MPG_EVAL_RECOVERY_JOBS_2026-12-07.json.

**Coordination:** repair branch `fix/mpg-eval-recovery-20261207` is pushed separately; Claude's active research checkout remains at 88d5e58 and is not modified. Do not duplicate these reruns. Original DLI-best 26367090 was queued and is left untouched; no DLI-best replacement submitted. Existing timing and Qdrant jobs/stages are untouched. Once all required full-memory evaluations pass, B/caps still need their existing verification/freeze process. No new capped jobs or performance claims in this recovery.

## Completed evaluation admissions

## Five M-PG evaluations admitted; DLI-best replacement 26374549 pending

**Completed and independently admitted:** E1 26374185 (1m18s), HNSW 26374328 (47s), CLI 26374329 (1m14s), C-CLI 26374330 (1m19s), IVFFlat 26374331 (1m26s), all exit 0. Each archive passed 12 file hashes, verified host/container memory accounting at 103079215104 bytes, nonzero sampling, clean shutdown and all three 64-query passes with zero inconsistent results: 960/960 total. This is engineering admission, not a released memory-performance comparison.

**Author-approved cancellation/replacement:** original DLI-best 26367090 was rechecked as Q, then cancelled because its known-bad script would repeat the missing-cgroup failure. It is superseded, not reported as a measured failure. Replacement 26374549 uses the same snapshot and knob 7000, 8 CPUs/96 GB/100 GB scratch/4 h, from `$ROOT/a10-20261202/mpg-eval-dli-best-replacement-b52f515/`; all 13 input hashes passed, input-manifest SHA-256 `13a1f1fffbb7460c4711ca2fc6e7ef1c766e3ed39b09959b19364f05d2b3f623`, source b52f515ff0e427eaa9cdf9f22f797795b558f38b. Outcome pending. No other original job or Qdrant artifact changed.

Combined small receipt: MPG_FULL_MEMORY_ADMISSIONS_PARTIAL_2026-12-07.json, SHA-256 `68ba3fd44c0d376dfab96b49cea1231379b7951813f1dd1369587034286cc432`. Raw runs and counters stay on MetaCentrum. B and the 18 memory caps are not final until all six evaluations pass and the existing verification/freeze requirements are met. No capped job submitted. The isolated repair branch remains the handoff; Claude's active research checkout is unchanged at 88d5e58.

## DLI-best launcher repair and recorded retry

## DLI-best infrastructure retry 26375164 — final B still pending

26374549 failed after one second before measurement. Its missing output prevents a conclusive historical shell trace; a path-string stage-guard defect was independently reproduced in the pinned container using two bind aliases. See task43/mpg/MPG_DLI_BEST_LAUNCHER_FAILURE_26374549.md. No accepted evaluation is invalidated.

Recorded infrastructure retry 26375164 submitted from pushed 2a171e8b103e510180e5261785addc209aeaa3cd, stage `$ROOT/a10-20261202/mpg-dli-alias-retry-2a171e8/`, input-manifest SHA-256 `1108efebc540f3891db490a14b9dad5d934b19ae7d33922a340f707b214b8d57`. All 13 input hashes passed. Same DLI-best snapshot, knob 7000 and 8 CPUs/96 GB/100 GB scratch/4 h. Launcher compares directory identity, reports its failing line, and PBS stdout/stderr have explicit storage destinations. No measurement policy or native binary changed. Outcome pending. Another failure stops this recovery for author review; no silent further rerun.

Budget preparation is implemented and tested but not run without all six admitted evaluations: exact snapshot hash matching, checksum-verified F metadata and its file-size sum, registered settings, B=max sampled anonymous+shared memory, and exact ceil-MiB(B+fF). It preserves the feasibility stop if B/caps cannot accommodate fixed allocations; it never invents or pads B. No memory caps frozen or capped jobs submitted. Claude's research checkout remains untouched; work continues on the isolated repair branch.

## Six-arm base admitted; measured budget review

## AUTHOR ACTION: six M-PG bases admitted; feasibility-guard review required

**Complete:** all six full-memory evaluations independently admitted, 1152/1152 consistent query-pass results. DLI-best retry 26375164 exited 0 after 00:02:14; its 12 archive hashes, host/container memory proof, sampling and shutdown passed. Failed launcher attempt 26374549 and cancelled original 26367090 remain disclosed. No further recovery job is needed.

**Measured B:** 246415360 bytes = 235 MiB (DLI-best sampled anonymous+shared peak). All six footprint metadata sums/checksums and evaluated snapshot hashes verified. The operational budget helper blocks because B < configured shared_buffers (256 MiB). No padding or bypass applied. Arithmetic proposals from the unchanged formula are documented in task43/mpg/MPG_MEMORY_BASE_REVIEW_2026-12-07.md; all complete caps exceed 256 MiB, minimum 293 MiB, but they are NOT approved caps. They describe the existing 100K validation snapshots, not a 1M result.

**Author decision:** approve the proposed guard correction (check each complete cap against configured shared_buffers, retaining measured B and the formula), or request a bounded accounting diagnostic. Startup/client headroom and 10-Hz sampling limitations are explicit. M-PG freeze and submission authorization still precede capped evaluations; no capped job submitted. The first read-only budget-tool invocation failed on isolated Python imports before data reads; corrected entrypoint and rerun preserved the same inputs and arithmetic. See the report and derived JSONs for source revisions and hashes.

Work remains isolated on fix/mpg-eval-recovery-20261207; Claude's active research checkout is unchanged. Raw results remain on MetaCentrum. Peer cross-check remains required before releasing memory-performance conclusions.
