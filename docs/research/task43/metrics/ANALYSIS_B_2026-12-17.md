# Page-reuse analysis: details fixed before any result was read

17 December 2026. The [protocol](PROTOCOL_2026-12-16.md) sets the question, the runs and the rule. It leaves some details
open. They are fixed here, after the runs finished and before any recall, work, size or latency value of B1 or B2 was
read. Known before this note: file structure, gate outcomes, run times, and the two F values that set the caps.

## B1, four cells: W1 and W2, E1 and DLI-best

- **Time:** `shard_server_ns`. **Median:** order statistic s[⌊n/2⌋], zero-based, as elsewhere in Task 4.3.
- **Point estimate:** exp of the mean of log(median on / median off) over 2 orders × 4 batches × 5 budgets (5,000 to
  80,000), all weighted equally.
- **Interval:** 10,000 resamples, a new `default_rng(20261204)` per cell. Within a resample, batches run in the order 5, 10,
  15, 20 and each draws `integers(0, 250, 250)` once. That draw serves both settings, all budgets and both orders.
  `numpy.percentile` at 2.5 and 97.5.
- **Rule:** "within tolerance" if 0.95 ≤ lower and upper ≤ 1.05, otherwise "author decides".
- **Also reported per order:** rows with identical answers, recall and work out of 6,000; models that differ, by
  publication position; index bytes and their ratio; unreachable and reusable pages; mean recall and work per batch and budget;
  the latency ratio of each order. No test is applied to them.

## B2, six runs

Per arm, f and pass: recall, p50 and p95 (zero-based 500 and 950 of 1,000 sorted `client_ns`), mean scored vectors, server
read bytes, major faults, cgroup peak, F and cap. The released values are shown beside them, without a test. New models and a
smaller F both differ from the released runs, so a difference is not attributed to one of them.

## Limits to state with the result

- The two W1 E1 jobs ran at the same time on one machine, elmu1-20. The paired comparison is inside each job.
- W2 DLI-best ran on the fixed build `d852ba0`, the other cells on the sealed build.
- One stream seed and one dataset. Training used one thread, while the Task 4.3 runs used four.

**Second analyzer.** It should be written from this note and the protocol, without opening `tools/pg_reuse_analysis.py` or
its test. Agreement: 1e-9 relative, identical decisions.

## Inputs, committed before the analysis job

| Item | SHA-256 |
|---|---|
| `reuse-inputs.json`, 8 paired jobs and 6 cap runs | `8670c4ad7c0f5e017850a4828905f612827b8f651925bd08af31ff0edceee0a4` |
| Stage `pg-reuse-analysis-stage-d0d2635`, `inputs.sha256` | `61802390b5c73c0fc40bac4c3683d6510524cfebb3ba97729dd13215e5f371a2` |

The job rebuilds the list and stops if it differs. The output hash is committed before the output is opened.

## Output, committed before any result was read

Job 26572388 ended with exit 0 on 17 December, 02:37 CET. It rebuilt the input list with the hash above.

| File | SHA-256 |
|---|---|
| `reuse.json` | `a6dbb50e67e4b39a15846d82129fc305e31c1a2b1756d56699dc0cef683c17b0` |

Only the number of entries was checked: 4 cells and 18 cap rows. The file is on brno2 in
`lmi-metacentrum/pg-metrics-20261216/analysis-reuse-26572388.pbs-m1.metacentrum.cz/`. Nothing is released until the second
analyzer agrees.

## Comparison with the second analyzer, 17 December 2026: agreed

Qdrant output `REUSE_PG_independent.json` `825dd918ec0521d7a11bb11594b42406a9a99402962815cf840342fc48122829`, committed
(`10666224d`) before that side opened ours. They compared both files: **1,138 numbers agree (largest relative difference
2.9e-16), with all four decisions.** Their first two runs stopped at checks of their own and produced no output; no estimator or
threshold changed. Our own repeat of the comparison waits for access to the cluster.

Results: `docs/research/task43/PAGE_REUSE_RESULTS.md` on `research/cli-postgresql-20261128`.
