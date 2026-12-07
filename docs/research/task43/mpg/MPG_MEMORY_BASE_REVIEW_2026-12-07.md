# M-PG six-arm base and feasibility review — 7 December 2026

**All six full-memory evaluations pass engineering admission. The budget table
is blocked for author review; no caps are frozen or submitted.** This note
describes the existing 100K validation snapshots, not a 1M result or a
cross-engine performance verdict. Peer checking remains required.

## Accepted evidence

| Arm | Accepted job | Knob | Complete query-pass checks |
| --- | --- | --- | --- |
| E1 | 26374185 | 20000 | 192/192 |
| DLI-best | 26375164 | 7000 | 192/192 |
| HNSW | 26374328 | 30 | 192/192 |
| CLI | 26374329 | 10000 | 192/192 |
| C-CLI | 26374330 | 5000 | 192/192 |
| IVFFlat | 26374331 | 8 | 192/192 |

All jobs exited 0. Every archive passed 12 file hashes, three complete passes,
zero answer-consistency failures, verified host/container accounting at the
96-GiB limit, nonzero memory samples, and server shutdown before checksums.
The final DLI-best job took 00:02:14. Its admission receipt is
`../../MPG_EVAL_ADMISSION_26375164.json`; archive-manifest SHA-256:
`cd5dc3cf2944afd8876bda1d497a542888ab320db0e1bd915f2b0c2033fa7911`.
Total admitted query-pass results: **1,152/1,152**.

The cancelled original 26367090 and failed replacement 26374549 remain in the
history. The latter's confirmed stage-guard defect, missing historical trace,
and single infrastructure retry are disclosed in
`task43/mpg/MPG_DLI_BEST_LAUNCHER_FAILURE_26374549.md`. No native binary or scientific
measurement setting was changed by that launcher repair.

## Measured B and verified F

The registered calculation gives **B = 246,415,360 bytes = 235 MiB**, from
DLI-best. It is the maximum sampled anonymous-plus-shared-memory peak across
all six arms and all three passes; file cache is excluded. It is not PBS peak
RSS and does not include setup/restore phases outside the sampler interval.

For each arm, F is the sum of stopped-cluster regular-file sizes excluding
`pg_wal`, including heap, indexes and other cluster files. The derivation
verifies the footprint metadata checksums, independently sums its file list,
and matches the base snapshot SHA-256 to the evaluated snapshot. It does not
replace F with an index-only or compressed archive size.

The pushed read-only tool `prepare_mpg_budgets.py` at
412dfa6b956177caaa36bd4447bebe44d467a0dd ran on MetaCentrum using
`../../MPG_BUDGET_INPUTS_2026-12-07.json`. Its input-list SHA-256 is
`692bb891d3c8662ad7cc8060e83b5111591a63b3092a9f38cb60a3967a4c896b`.
The small derived file `../../MPG_MEMORY_BUDGET_DRAFT_2026-12-07.json` has SHA-256
`1cd150da3e14de3a30b98500ec7ea4707c15c60f731d56df57373cd4cd391e1d`.
Raw runs remain on MetaCentrum.

## Arithmetic proposals only — not approved operational caps

The existing operational helper rejects B below configured shared_buffers
(256 MiB). It therefore correctly returned a blocked proposal under that
check; the source guard has **not** been bypassed or changed. The table below
is separately labelled arithmetic for review, computed from the unchanged
formula ceil_MiB(B + fF), not a ready-to-submit budget manifest.

| Arm | Verified F (bytes) | f = 1 (MiB) | f = 1/2 (MiB) | f = 1/4 (MiB) |
| --- | ---: | ---: | ---: | ---: |
| E1 | 593,241,403 | 801 | 518 | 377 |
| DLI-best | 651,748,668 | 857 | 546 | 391 |
| HNSW | 401,605,014 | 619 | 427 | 331 |
| CLI | 240,500,909 | 465 | 350 | 293 |
| C-CLI | 253,051,053 | 477 | 356 | 296 |
| IVFFlat | 361,890,198 | 581 | 408 | 322 |

All 18 complete arithmetic caps exceed 256 MiB; the smallest is 293 MiB.
These are caps for the verified **100K base snapshots**. A larger snapshot
requires its own verified F and feasibility review.

## Proposed guard correction — author approval required

Configured buffer capacity and a sampled charged-memory peak are not identical
quantities. B below capacity alone does not establish that the controller
omitted shared buffers. Conversely these archives do not preserve per-component
peaks or shared-memory backing details, so the exact attribution of the 21-MiB
gap is unavailable. Do not silently pad B to 256 MiB or invent missing samples.

Proposed dated clause for author review:

> Retain measured B=235 MiB and the formula ceil_MiB(B+fF). Replace the helper's
> requirement that B alone exceed configured shared_buffers with a requirement
> that each complete proposed cap accommodate configured shared_buffers.
> Preserve exact controller/swap-cap checks, fixed PostgreSQL settings, query
> consistency, clean shutdown and all failure reporting. A failed startup or
> capped evaluation is reported and stopped, never repaired by increasing the
> cap after observing it. This changes neither B nor the cap formula.

Concretely, the current helper's `base_bytes < shared_buffers_bytes` rejection
would move to a check on each computed `budget_bytes`. The change is **not
implemented**. This lower bound does not prove that startup/client overhead
also fits: setup/restore is outside the B sampling interval, and 10-Hz samples
can miss short peaks. A smallest-cap validation canary should precede broader
capped releases after the author freezes and authorizes the design. If more
accounting evidence is required, a bounded component/backing diagnostic can
be proposed instead of altering the rule.

## Reproducibility and failed analysis attempt

The first read-only derivation at 277b8df failed before reading data because
Python `-I` excludes the script directory from imports. The standalone entry
point was fixed at 412dfa6 and regression-tested; the second run used the same
six-run input list. No estimator, threshold or measurement changed. Footprint
tests reject altered metadata, WAL-inclusive lists, duplicates and incorrect
size sums. No new compute job was needed for this derivation.

The repair and evidence stay on `fix/mpg-eval-recovery-20261207`; Claude's active
research checkout is untouched. Next gate: peer/author review of the guard and
100K scope, then freeze/authorization before any capped evaluation.
