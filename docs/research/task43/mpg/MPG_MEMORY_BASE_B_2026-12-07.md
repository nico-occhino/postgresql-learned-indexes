# M-PG memory base B and budgets — dated note, 7 December 2026

Written before any capped evaluation, under the author-approved definition of 7 December 2026 (preregistration draft,
"M-PG memory base B"): **B = max over the six arms of the peak anonymous memory during the three full-memory passes +
the configured shared_buffers (256 MiB)**.

## Inputs

Diagnostic full-memory evaluations of the six admitted 100K base snapshots (stage `mpg-bdiag-46e1008`, source
`46e1008`), anonymous and shared memory sampled separately (cgroup v1 `total_rss`, `total_shmem`, 10 Hz). Every job:
exit 0, archive SHA256SUMS verified, consistency gate passed (0 inconsistent rows), shared_buffers 256MB, 96 GiB limit.

| Arm | Job | Knob | Peak anonymous (bytes, max over passes) | Peak shared (bytes) |
|---|---|---:|---:|---:|
| E1 | 26375428 (retry of 26375333) | 20,000 | 47,681,536 | 195,936,256 |
| DLI-best | 26375334 | 7,000 | **50,348,032** | 197,681,152 |
| HNSW | 26375335 | 30 | 45,895,680 | 185,991,168 |
| CLI | 26375336 | 10,000 | 49,938,432 | 193,855,488 |
| C-CLI | 26375337 | 5,000 | 50,016,256 | 193,265,664 |
| IVFFlat | 26375338 | 8 | 49,508,352 | 194,547,712 |

E1's first job 26375333 exited 1 after one second on zenon7 with no stdout/stderr returned (the signature of
26374549); the author authorised one recorded retry with explicit log paths, which passed. The first failure remains
undiagnosed (its explicit-log retry shows only normal output).

## B

**B = 50,348,032 + 268,435,456 = 318,783,488 bytes = 304.016 MiB** (DLI-best's peak anonymous memory plus
shared_buffers). The earlier sampled anonymous + shared peak (235 MiB, Codex's review) is superseded by this
definition; its measurements stand as recorded.

## Budgets for the 100K base snapshots, ceil_MiB(B + f·F)

F = the verified stopped-cluster file bytes without `pg_wal` of each base snapshot.

| Arm | F (bytes) | f = 1 (MiB) | f = 1/2 (MiB) | f = 1/4 (MiB) |
|---|---:|---:|---:|---:|
| E1 | 593,241,403 | 870 | 587 | 446 |
| DLI-best | 651,748,668 | 926 | 615 | 460 |
| HNSW | 401,605,014 | 688 | 496 | 400 |
| CLI | 240,500,909 | 534 | 419 | 362 |
| C-CLI | 253,051,053 | 546 | 425 | 365 |
| IVFFlat | 361,890,198 | 650 | 477 | 391 |

All 18 budgets exceed shared_buffers (smallest 362 MiB). **Scope:** the registered M-PG capped evaluations run on the
end-of-W1 snapshot of the 1M plan (step 2 builds, `MODE=mpg-build`, not yet run); their budgets use B above and each
1M snapshot's own verified F. This table is the 100K arithmetic only. Nothing here authorises a capped job.
