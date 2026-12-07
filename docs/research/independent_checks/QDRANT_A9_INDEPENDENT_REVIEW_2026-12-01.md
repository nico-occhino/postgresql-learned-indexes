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

## 2026-12-01 addendum — query representation and plan-only checks

### Confirmed native call paths at `4d2f5d408`

The plain full scan and the learned candidate scorer **both round each query
component to Float16 before scoring**. This applies to Cosine, Dot and
Euclid on dense Float16 storage with quantization disabled. The common
conversion occurs after metric preprocessing. Cosine normalizes in Float32
before rounding. Dot and Euclid leave the incoming Float32 vector unchanged
before rounding.

| Path | Hops to the common scorer |
|---|---|
| Plain segment full scan | DLI's level-zero remainder invokes `index.search` on the original nearest query (`lib/collection/src/collection_manager/dli_native_route.rs:509–510,527–544`). Mutable and read-only plain indexes delegate to the same view at `lib/segment/src/index/plain_vector_index/read.rs:31–39` and `lib/segment/src/index/plain_vector_index/read_only/read.rs:19–27`. The view creates `BatchFilteredSearcher` with no quantized scorer and calls `peek_top_visible` (`lib/segment/src/index/plain_vector_index/read_view/search.rs:81–104`). The visible scan calls `score_chunk` (`lib/segment/src/index/hnsw_index/point_scorer.rs:548–594,754–759`). The S-LMI frontier's plain branch also scores every candidate using the unquantized profiled scorer (`lib/collection/src/tests/lmi_lifecycle/dli_selection_frontier.rs:1195–1202`). |
| LMI and DLI bucket candidates | The S-LMI frontier sends the original nearest query and selected offsets with `quantized=None` (`lib/collection/src/tests/lmi_lifecycle/dli_selection_frontier.rs:1141,1181–1188`). The regular LMI implementations pass the original query through the same candidate helpers (`lib/segment/src/index/lmi_index/mod.rs:548–552,578–585` and `lib/segment/src/index/lmi_index/read_only.rs:175–182`). The DLI frontier calls `route_pinned_traced` (`dli_selection_frontier.rs:323–333`), whose learned branch gathers the selected postings and scores them with `None` on the profiled path or the ordinary `score_candidates` wrapper (`dli_native_route.rs:558–571,627–637`). That wrapper supplies `None` for quantization (`lib/segment/src/index/candidate_scoring.rs:20–58`). The ordinary and profiled helpers both construct `BatchFilteredSearcher` and score the visible iterator (`candidate_scoring.rs:140–169,255–272`). Batch scoring calls `raw_scorer.score_points` (`point_scorer.rs:635–641,698–705`). |

Both paths then take these steps:

1. With quantization absent, `BatchFilteredSearcher::new` calls
   `vectors.build_raw_scorer(query)`
   (`lib/segment/src/index/hnsw_index/point_scorer.rs:450–471`).
2. The mutable storage builder calls `new_raw_scorer`, which dispatches
   half storage variants to `raw_scorer_impl`
   (`lib/segment/src/vector_storage/raw_scorer.rs:74–97,147–151`).
   The read-only builder makes the same dispatch for `DenseHalf`,
   `DenseGraphInlineHalf` and `DenseChunkedHalf`
   (`lib/segment/src/vector_storage/read_only/mod.rs:83–96`).
3. `raw_scorer_impl` selects `CosineMetric`, `EuclidMetric` or
   `DotProductMetric` for the half element type. The nearest branch
   constructs `MetricQueryScorer` and wraps it as `RawScorerImpl`
   (`raw_scorer.rs:227–249,257–270,399–403`).
4. `MetricQueryScorer::new` preprocesses the query, then calls
   `TElement::slice_from_float_cow`
   (`lib/segment/src/vector_storage/query_scorer/metric_query_scorer.rs:36–55`).
   The half implementation calls `f16::from_f32` on each component
   (`lib/segment/src/data_types/primitive.rs:76–79`).
5. `RawScorerImpl::score_points` calls `score_stored_batch`.
   It passes the already converted query and stored half vector to
   `TMetric::similarity` (`raw_scorer.rs:492–499`,
   `metric_query_scorer.rs:74–87`). Those implementations are in
   `lib/segment/src/spaces/metric_f16/simple_cosine.rs:28–86`,
   `simple_dot.rs:22–56` and `simple_euclid.rs:22–66`.
   On the x86 AVX path, the half operands widen to Float32 for dot
   accumulation or subtraction and squared-distance accumulation
   (`metric_f16/avx/dot.rs:30–62`, `metric_f16/avx/euclid.rs:30–70`).
   The widening preserves the earlier half rounding.

**The same representation mismatch applies to the primary cosine plans.**
`research/dli/final_benchmark/fb_plan.py:80–82,292–298,312–316` normalizes
the query in Float32, then widens to Float64 without casting to half.
A9 Cosine delegates to the same helper. A9 Dot and Euclid also widen
without rounding (`research/dli/final_benchmark/a9/a9_plan.py:40–60`).
This is a mismatch between the planner's oracle and target scorer, separate
from whether the cosine implementation changed in the new commits.

### Plan-only measurement protocol

The audit compares each batch's stored G1 tie set with a recomputation that
uses the same corpus representation and metric, after narrowing the
preprocessed query to Float16 and widening it to Float64 for accumulation.
It retains the planner's ε formula, evaluated on the respective operands.
This isolates the query conversion while holding the arithmetic model
constant. The rounded-query top 30 is an exhaustive oracle under that
representation, ordered by score then smaller ID. CPU-specific Float32
rounding in production scoring can still perturb close ranks.

The analysis checks the corpus, query, insert/delete and archived tie
files against their pinned digests. It reconstructs every batch's live
membership and verifies the plan hash of the live IDs. It first reproduces
the original unrounded G1 set before comparing the rounded variant.
The auxiliary top-30 order check permits only exact score ties, proven
by an independent product sum for every changed rank. Vectors with the same live interval are scored once per
query representation. Keeping candidates within ε of each group's 30th
score preserves the global tie set, since a group's 30th score is a lower
bound on the 30th score of any batch containing that group. A local
known-answer check compared this merge against brute force in 20 cases
covering deletes and ties. Synthetic Cosine, Dot and Euclid archives
from the pinned planner also reproduced all 63,000 unrounded query
snapshots in the end-to-end fixture.

Counts include batch 0 and use every test query. One query can contribute
in multiple batches. The audit also records distinct affected query
ordinals per plan. An ID outside the original tie set shows that the
rounded-query oracle is penalized under the frozen rule. It gives no
measurement of how often the running indexes return those IDs.

### Plan findings

All 16 cells passed the original tie-set reproduction check, covering
336,000 query snapshots. Each row below covers 21,000 snapshots.
The A9 seed is 20261206. The two primary plans use seed 20261201.

| Plan | Metric | Changed tie-set query snapshots | Distinct query ordinals with a changed tie set | Rounded-query top-30 IDs outside original G1 | Query snapshots with an outside ID |
|---|---|---:|---:|---:|---:|
| agnews-mxbai-1024-euclidean-W1 | euclid | 91 | 84 | 0 | 0 |
| agnews-mxbai-1024-euclidean-W2 | euclid | 117 | 109 | 0 | 0 |
| arxiv-nomic-768-normalized-W1 | cosine | 169 | 147 | 0 | 0 |
| arxiv-nomic-768-normalized-W2 | cosine | 173 | 149 | 0 | 0 |
| coco-nomic-768-normalized-W1 | cosine | 471 | 335 | 0 | 0 |
| coco-nomic-768-normalized-W2 | cosine | 367 | 284 | 0 | 0 |
| dreams-W1 | cosine | 60 | 47 | 0 | 0 |
| dreams-W2 | cosine | 53 | 51 | 0 | 0 |
| imagenet-align-640-normalized-W1 | cosine | 174 | 110 | 0 | 0 |
| imagenet-align-640-normalized-W2 | cosine | 196 | 176 | 0 | 0 |
| landmark-nomic-768-normalized-W1 | cosine | 174 | 146 | 0 | 0 |
| landmark-nomic-768-normalized-W2 | cosine | 147 | 123 | 0 | 0 |
| llama-128-ip-W1 | dot | 806 | 530 | 32 | 32 |
| llama-128-ip-W2 | dot | 667 | 458 | 42 | 42 |
| Primary SISAP23 W1 | cosine | 73 | 61 | 0 | 0 |
| Primary SISAP23 W2 | cosine | 90 | 74 | 0 | 0 |

Float16 query rounding changed 3,665 A9 tie sets. All 74 outside IDs were
in the inner-product plans, with one outside ID per affected query
snapshot. A9's five cosine datasets and the Euclidean dataset had zero
outside IDs. The primary W1 and W2 plans changed 163 tie sets and had
zero outside IDs. The Llama result establishes an oracle disagreement on
the actual plan inputs. Its effect on any evaluated search arm is
unmeasured here.

### Euclidean teacher sample

On the stored agnews-mxbai-1024-euclidean corpus, a uniform sample of
100,000 rows without replacement and 10,000 initial centers used PCG64
seed 20261201. Five Lloyd updates fitted fixed centers on the sample,
using Float64 means and retaining the previous center for empty
clusters. This is a fixed-seed diagnostic, with NumPy 1.26.4 and a
Float32 BLAS dot product plus independently rounded centroid bias. The
reference used Float64 scoring to shortlist contenders conservatively,
then computed their squared distances by direct subtraction. Both methods
used the lower center ID at exact ties.

| Quantity | Observed |
|---|---:|
| Rows assigned differently | 0 / 100,000 |
| Rows assigned to a strictly farther center | 0 / 100,000 |
| Largest relative squared-distance excess | 0 |
| Largest relative Euclidean-distance excess | 0 |

The sample gives no evidence that the cancellation counterexample
changes assignments on these rows and centers. This remains a
sample-specific result. Training labels can affect where candidates
are routed. The subsequent scoring kernel uses the stored vectors and
its own metric, independent of teacher distances.

### Audit provenance

- Job 26190886 produced 15 checked plan cells with the optimized
  environment. The auxiliary ordered-top-30 assertion stopped at
  primary W2 batch 5, query ordinal 829. The original tie set matched.
  The resumed job independently summed the differing dot products and
  accepted only equal-score permutations. It found three such
  primary W2 snapshots, with 22, 30 and 30 changed ranks. The latter
  two changed membership within the exact boundary tie. All tie-set
  equality checks remained in force.
- After verification of the reused cell hashes, job 26191093 completed
  primary W2 and the teacher diagnostic, and exited 0 in 2:25. The initial job
  26190738, using system reference BLAS, contributed no evidence.
- Analysis archive relative to the project storage root:
  `postgresql-cli-replication-20261129/a9-plan-only-audit-final-20261201.bkUs2QGJ`.
  Final stage manifest SHA-256
  `0d3d7c9860098ed03a90717e9a186ca6045c5dc1a5a5fd82cf70131d1e3f7767`.
  Reused-cell manifest SHA-256
  `a88a7b7230d88fb142b91ddce213606e1041e3a8628a52713155888fce4dbee2`.
- [Per-batch evidence, plan and corpus hashes, and teacher sample hashes](../QDRANT_A9_PLAN_ONLY_ADDENDUM_2026-12-01.json).
  Derived JSON SHA-256
  `2eff58c5d239aff83db610122b14543aff56a566de14192b4ed15a321dd997e0`.
- The audit read plan and corpus inputs only. It did not open A9 run
  outputs, `gates.json` or `rows.jsonl`.
