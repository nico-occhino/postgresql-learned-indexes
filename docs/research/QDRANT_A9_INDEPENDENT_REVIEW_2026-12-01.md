# Qdrant A9 independent engineering review — 2026-12-01

Read-only review of `research/final-benchmark-20261126` at
`4d2f5d4081f8c2f2572d4e80d31b19449b354011`, including
`41b787803e7ede9f0fae4c525603ad055dbf5fc0`. Qdrant file references
below refer to that reviewed tip. Evidence consists of source inspection and
small arithmetic counterexamples. A9 results were unopened.

## Findings, highest severity first

### High — G1 can reject a valid Float16 rank-30 result for either new metric

- `research/dli/final_benchmark/a9/a9_plan.py:40–60,104–113` rounds the
  corpus to Float16 and scores in Float64 against the Float32 query. The G1
  tie set admits rows only within ε of the rank-30 score.
- The frontier routes on the original query and passes it to candidate
  scoring (`lib/collection/src/tests/lmi_lifecycle/dli_selection_frontier.rs:1184–1202`).
  The non-quantized candidate path reaches the native raw scorer
  (`lib/segment/src/index/candidate_scoring.rs:257–272`,
  `lib/segment/src/vector_storage/raw_scorer.rs:83–97,241–249,266–270`).
  For half storage, `lib/segment/src/vector_storage/query_scorer/metric_query_scorer.rs:36–63,84–86`
  and `lib/segment/src/data_types/primitive.rs:76–79` convert the query to
  Float16 before scoring. The storage oracle check compares corpus row
  bytes (`research/dli/final_benchmark/a9/a9_oracle_check.py:32–41`).

The following cases use exact Float16 corpus coordinates, zero padding and
29 distinct IDs with the same strictly better vector. Either remaining ID
is correct at rank 30 under the native score. Give the second alternative
the lower ID and the native merge returns it by its tie-break
(`dli_selection_frontier.rs:1209–1215`). The G1 oracle keeps only the first. I verified the scores and IEEE rounding with Python's `struct` and
the reviewed ε formulas.

| Metric and dimension | Float32 query (native query is (1, 1)) | Rank-30 alternatives | Strictly better vector | Planner score gap | Planner ε |
|---|---|---|---|---:|---:|
| Dot, 128 | (1 + 2⁻¹², 1) | (1, 0), (0, 1) | (2, 2) | 0.000244140625 | 0.000030521304 |
| Squared L2, 1024 | (1 + 2⁻¹¹, 1) | (2, 1), (1, 2) | (1, 1) | 0.0009765625 | 0.000813420190 |

The planner's running cutoff correctly preserves candidates within its own
ε tie band. The issue is the score contract at that cutoff. Float32
arithmetic bounds by themselves do not cover Float16 query conversion.
Even on identical operands, an ordering guarantee would need to account
for error on both the cutoff and candidate scores, using bounds for the
actual reduction. The examples establish a possible false miss, with
frequency and impact on A9 verdicts unmeasured.

### Medium — Float32 Euclidean teacher can select a farther centroid

`lib/segment/src/index/lmi_index/spherical_kmeans.rs:60–67,92–103,162–179,255–275`
implements centroid assignment as an argmax of dot product minus half the
squared centroid norm. This is equivalent to nearest centroid in exact
arithmetic. The production kernel uses Float32 centroids and norms
rounded to Float32 bias. Cancellation can erase meaningful differences.

For 1,024 coordinates, let the query and both centroids start with 1,023
copies of 256. Give the query last coordinate 1, lower-ID centroid last
coordinate 0, and higher-ID centroid last coordinate 1. The true squared
distances are 1 and 0, respectively. Both Float32 biased scores round to
33,521,664, so the strict comparison keeps the farther, lower-ID centroid.
These inputs are exactly representable even as half. This can change a
teacher label, a centroid update and ultimately bucket membership. The
small metric reference test at `spherical_kmeans.rs:625–646` exercises
the scalar oracle. The thread-parity test compares the native kernel with
itself and gives no bound on its error versus direct squared distance.

### Medium — S-LMI/4 measures the plain tail but the gate does not prove a rebuild every fourth batch

`lib/collection/src/tests/lmi_lifecycle/dli_sisap_scaling_benchmark.rs:2634–2656,2932–2955,2967–2981`
sets the optimizer limit to zero on off-batches and one on scheduled
batches. The update callback waits for prior workers
(`lib/collection/src/shards/local_shard/updaters.rs:74–86,109–126`) and
the worker skips optimization at limit zero
(`lib/collection/src/update_workers/optimization_worker.rs:143,184–203`).
Learned dense segments are nonappendable
(`lib/segment/src/types.rs:2252–2260`). New points in the off-batch
plain tail therefore go through the exhaustive remainder path, which adds
its scored vectors to both `plain_scored` and `scored_total`
(`lib/collection/src/tests/lmi_lifecycle/dli_selection_frontier.rs:1195–1218`).

The limit of one controls concurrency. A successful scheduled batch can
still have no rebuild if no segment is eligible, and it can run multiple
optimization tasks sequentially. The threshold is part of the PBS
configuration (`research/dli/final_benchmark/a9/a9.pbs:218–220,235–241`).
The Green wait and `static_rebuild` Boolean report scheduler state and
intent, respectively
(`dli_sisap_scaling_benchmark.rs:2608–2628,2967–2981`). The
release analyzer's gate
(`research/dli/final_benchmark/analyze_final.py:254–307`) does not
establish actual learned/plain topology or completed rebuild count. An
all-plain snapshot can still satisfy checks on recall and total work.
Distinguish scheduled batches from observed publication events when
interpreting this arm.

### Low — cosine compatibility is supported by inspection; byte identity is unverified

`lib/segment/src/index/lmi_index/spherical_kmeans.rs:60–103,130–144,220–246,309–319`
preserves spherical normalization, centroid update order and the native
dot kernel for cosine. The shared kernel now adds zero bias, which
preserves the ordering of finite scores, although addition can change a
negative-zero intermediate to positive zero. The spherical test at
`spherical_kmeans.rs:666–681` compares two post-change entry points to
the same clustering implementation with numeric equality. It provides
neither parent-versus-child byte comparison nor signed-zero coverage.
The trainer retains the spherical branch for cosine and uses plain means
for Euclidean and dot
(`lib/segment/src/index/lmi_index/training.rs:429–486`). The metric build
selects geometry explicitly (`lib/segment/src/index/lmi_index/build.rs:185–192`), and the build and
DLI activation retain the opt-in boundary for the new metrics
(`lib/collection/src/shards/local_shard/search.rs:47–64`). I found no
cosine ranking regression by inspection. Full bit identity across old
and new releases remains unverified.
