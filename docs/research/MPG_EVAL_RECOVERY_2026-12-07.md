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
