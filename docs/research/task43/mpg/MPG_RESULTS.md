# M-PG memory-budget results (PostgreSQL, 1M)

> **15 December 2026.** The E1 and DLI-best caps below count pages no search can read, so their ½ and ¼ are looser than
> the nominal fraction. See the [used-footprint results](MPG_USED_FOOTPRINT_RESULTS.md) beside those rows. Released
> numbers are unchanged.

**Status: released, 9 December 2026.** Two analyzers agree: this repository's `analyze_task43.py mpg` (output
`MPG.json`, SHA-256 `b64713bdd93cdb1646a46d08b8c8d60c8bb46928a061b8e24301c8954269c713`, input list `mpg_inputs.json`
`510f7f94…e3c5`) and the Qdrant side's independent `t43_independent.py` (output `475a1020…8e4a`, committed `5649bb2f7`
before it opened `MPG.json`; dated adaptation note `7ac942f12`): **859 values, 0 disagreements at 1e-9**, all 30 runs
admitted, one attempt. M-PG is descriptive: there are no decisions.

- **Protocol:** [PREREGISTRATION_TASK43_DRAFT.md](../PREREGISTRATION_TASK43_DRAFT.md), "Memory — M-PG", the IVFFlat
  known-answer decision and the B amendments of 7 and 8 December (final B: [note](MPG_MEMORY_BASE_B_1M_2026-12-08.md)).
- **Design:** the end-of-W1 1M snapshot of each arm, knob = the smallest grid point reaching mean G1 recall 0.90 under
  C1 on the 1,000 test queries at batch 20; three passes per run (pass 1 cold after cache eviction, passes 2–3 warm);
  memory cap = ceil_MiB(B + f·F), f = 1, ½, ¼, enforced by the job's cgroup (memory = memory + swap, page cache
  charged).
- **B (final) = 423,067,648 bytes** = the largest peak anonymous memory of the six full-memory runs (C-CLI 132,583,424)
  + the largest peak shared memory (290,484,224), both at 1M.

## 1. Builds, knobs and budgets
| Arm | F (bytes) | Knob | Recall at knob | Budget f = 1 / ½ / ¼ (MiB) |
|---|---:|---:|---:|---|
| [E1](MPG_PAGE_LEAK_LIMITATION_2026-12-13.md) | 5,684,077,882 | 28,000 | 0.9112 | 5,825 / 3,114 / 1,759 |
| [DLI-best](MPG_PAGE_LEAK_LIMITATION_2026-12-13.md) | 6,278,718,778 | 20,000 | 0.9238 | 6,392 / 3,398 / 1,901 |
| HNSW | 3,723,960,728 | 30 | 0.9042 | 3,955 / 2,180 / 1,292 |
| IVFFlat | 3,332,448,664 | 8 | 0.9395 | 3,582 / 1,993 / 1,198 |
| CLI | 2,088,394,927 | 20,000 | 0.9150 | 2,396 / 1,400 / 902 |
| C-CLI | 2,280,186,031 | 7,000 | 0.9270 | 2,579 / 1,491 / 948 |

**Cap limitation.** Leaked and reusable pages account for 41–47% of F on the two dynamic arms.
At nominal ¼, the budget above B covers about 0.42 of the used footprint for E1 and 0.47 for DLI-best.
See the [page census](MPG_PAGE_LEAK_LIMITATION_2026-12-13.md). W1 HNSW and IVFFlat lack this slack.

## 2. Latency under the caps (warm pass 3; p50 and p95 per request, ms; order statistic s[⌊p·n⌋])
| Arm | f = 1 p50 / p95 | f = ½ p50 / p95 | f = ¼ p50 / p95 | p50 at ¼ ÷ p50 at 1 (derived) |
|---|---|---|---|---:|
| [E1](MPG_PAGE_LEAK_LIMITATION_2026-12-13.md) | 30.297 / 35.281 | 30.928 / 35.976 | 72.280 / 199.192 | 2.39 |
| [DLI-best](MPG_PAGE_LEAK_LIMITATION_2026-12-13.md) | 27.465 / 31.310 | 27.512 / 31.480 | 50.715 / 108.748 | 1.85 |
| HNSW | 2.623 / 3.783 | 13.026 / 19.606 | 37.171 / 58.966 | 14.2 |
| IVFFlat | 27.225 / 39.429 | 31.926 / 45.468 | 262.441 / 435.811 | 9.64 |
| CLI | 77.256 / 79.826 | 828.421 / 890.613 | 1,287.817 / 1,322.183 | 16.7 |
| C-CLI | 64.336 / 65.298 | 331.866 / 374.156 | 490.198 / 517.059 | 7.62 |

**With page reuse on** (added 18 December 2026; released values above unchanged). These runs had page reuse off, so E1 and
DLI-best kept unreachable pages and got larger caps. The [page-reuse check](../PAGE_REUSE_RESULTS.md) rebuilt both snapshots
with it on. Same knobs and B, caps from the new F, warm pass 3:

| Arm | F, GB (off → on) | Caps, MiB (on) | p50, ms, f = 1 / ½ / ¼ (on) | p50 at ¼ ÷ p50 at 1, off → on (derived) |
|---|---:|---|---|---:|
| E1 | 5.68 → 4.25 | 4,459 / 2,432 / 1,418 | 29.7 / 32.4 / 174.6 | 2.39 → 5.9 |
| DLI-best | 6.28 → 4.82 | 4,997 / 2,701 / 1,552 | 27.1 / 28.5 / 116.3 | 1.85 → 4.3 |

The steeper slowdown comes from the tighter cap; it does not show that page reuse slows searches. **Quote the released E1 and
DLI-best slowdowns together with these.** One run per cell, no test; the other arms have no such pages and were not rerun.

- **Answers never change:** recall in every pass of every capped run equals the uncapped recall at the knob, and every
  run passed its consistency gate (same answers across passes, with the build and with the uncapped base run).
- **Every cap was enforced:** each job's cgroup limit equals its budget in bytes.
- **Reading pressure, warm pass 3 (bytes read by the server):** interpret reads against the [effective cap](MPG_PAGE_LEAK_LIMITATION_2026-12-13.md). At f = 1 every arm reads nothing after the cold pass;
  at f = ¼, E1 6.6 GB, DLI-best 3.3 GB, HNSW 5.7 GB, IVFFlat 41.2 GB, CLI 165.7 GB and C-CLI 60.8 GB per pass of 1,000
  queries. CLI and C-CLI already read 160 GB and 49 GB per pass at f = ½: their posting chains are re-read from disk
  for every query once they no longer fit.
- **Major faults** stay at 0–2 per pass: PostgreSQL reads index pages with `read()` into shared buffers, not through
  memory mapping, so read bytes, not faults, measure the I/O.

## 3. Full tables
Every pass (cold pass 1 included), peak memory components and the per-run records are in `MPG.json` and its table
rendering (`tools/task43_tables.py`). Cold pass 1 at f = 1 is 6.2–76.5 ms p50 and reads 1.7–2.3 GB (the evicted
snapshot loaded once).

## 4. Limits
- [13 December footprint limitation](MPG_PAGE_LEAK_LIMITATION_2026-12-13.md) documents how unreachable pages enlarged the E1 and DLI-best caps. Released values stand.
- B is final: peak anonymous + peak shared memory measured at 1M. Qdrant's A10.2/A14.2 B is a process base measured at
  100K and frozen with data, so "B" differs in definition between the engines; **neither study is a cross-engine
  comparison**, and latency is compared within PostgreSQL only.
- The cgroup is v1 with memory = memsw; page cache is charged. One snapshot per arm, one seed; 1,000 queries.
- The CLI arms' slowdown under a cap reflects their posting layout (one chain of heap TIDs per bucket, read per query);
  the cause of any particular cost is not decomposed here.
