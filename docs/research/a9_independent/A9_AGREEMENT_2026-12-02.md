# A9.6d independent agreement run — 2 December 2026

**Agreement failed.** compare.py returned 1. Both jobs were final with exit 0 before
the peer output was opened. Neither estimator was changed or rerun after examining differences.

## Provenance

| Item | Independent | Qdrant |
|---|---|---|
| PBS job | 26210433 | 26210329 |
| Walltime | 22:33 | 23:05 |
| Analyzer commit | b09e652a34bb06604226f4dbd0dd1fc705e34b1b | 82d5cff00 |
| NumPy | 1.26.4 | 1.26.4 |
| Resamples / seed | 10,000 / 20261204 | 10,000 / 20261204 |

Adapter commit is 2bdfa4706d4d83c0949d6714fbe2cafa7dd42928.
Independent Python was 3.12.15, with six processes and one numerical-library thread
per process. The PBS request was 8 CPUs and 96 GB.

Frozen input-list SHA-256, verified in both stages,
78acc0832519d8cc5672d90495d71ae5a8f2dcfdc9c5c9cabbb523b64984ba8c.

Exact command with stage/root variables follows.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1
"$ROOT/envs/py312-torch251/bin/python" "$STAGE/run_agreement.py" "$ROOT" "$STAGE/AGREEMENT_INPUTS_DRAFT.json" "$STAGE/result" --workers 6
```

Independent analyzer source SHA-256 is 49bf1c573ebcc522c0dc892f09b348677230b34774a066c8d2b67acb64c5806b.
Adapter SHA-256 is 3fdf5b82a4a6edea4143ba875bd9e6a1c41e8af2255054f29bb34c132b4c5ebf.

Independent stage is $ROOT/postgresql-cli-replication-20261129/independent-a9-agreement-20261202.cdezNmpS.
Peer output is under $ROOT/a9-20261130/analysis/a9-analysis-82d5cff00ab4-26210329.pbs-m1.metacentrum.cz/.
The full PBS suffix completes the abbreviated path in the request.
Comparison stage is $ROOT/postgresql-cli-replication-20261129/independent-a9-comparison-20261202.WN2o83LT.
Independent results and the comparison stage are read-only and checksum verified.
Original run outputs remain on MetaCentrum.

## Field agreement

All 150 registered metric rows are present in the normalized inventory.
The independent engine completed 118 paired tasks, with 34 guard failures.
Those failures account for 48 registered metric rows. No peer estimate was
substituted for a blocked independent estimate.

| Field | Matching | Mismatching | Detail |
|---|---:|---:|---|
| R | 102 | 48 | All computed ratios match; 48 unavailable independent ratios |
| Ordinary CI endpoints | 196 | 104 | 96 unavailable endpoints, 8 unequal computed endpoints |
| Bonferroni CI endpoints | 196 | 104 | 96 unavailable endpoints, 8 unequal computed endpoints |
| Final decision field | 94 | 56 | Includes agreement on absent verdicts |
| Pre-bound decision field | 134 | 16 | Missing independent metadata on blocked rows |
| Reporting labels | 82 | 68 | Guard failures and HNSW caution annotation |
| Rejected-resample count | 98 | 52 | 48 unavailable counts and 4 computed differences |
| Attained share | 102 | 48 | Unavailable on blocked rows |
| Bound-batch metadata | 102 | 48 | Unavailable on blocked rows |

In total, 494 of 750 numeric fields match. Of the 256 unmatched numeric fields,
240 are unavailable values and 16 are unequal computed CI endpoints.
Seventy-four metric rows match every checked field. All 16 primary/sensitivity
A9-A rows match every checked field. This is an agreement observation, with no new thesis verdict.

## Independent guard failures

All 34 errors are ValueError: nonmonotone scored work in comparisons against
S-LMI/4. The unchanged analyzer rejects any per-query decrease across consecutive
knob settings at analyze.py lines 96–97. This unconditional guard is incompatible
with these gate-admitted static archives and blocks their independent estimates.
It also blocks the four retained-batch A7.5 metric rows. The earlier archive
receipt verification remains valid and separate from this analyzer failure.

| Variant | Dataset | Workload | Family | Paired task |
|---|---|---|---|---|
| f16_query | llama-128-ip | W1 | A9-B | DLI-best / S-LMI/4 |
| primary | agnews-mxbai-1024-euclidean | W1 | A9-B | DLI-best / S-LMI/4 |
| primary | agnews-mxbai-1024-euclidean | W2 | A9-B | DLI-best / S-LMI/4 |
| primary | arxiv-nomic-768-normalized | W1 | A9-B | DLI-best / S-LMI/4 |
| primary | arxiv-nomic-768-normalized | W1 | A9-C | C-CLI / S-LMI/4 |
| primary | arxiv-nomic-768-normalized | W1 | A9-C | CLI / S-LMI/4 |
| primary | arxiv-nomic-768-normalized | W2 | A9-B | DLI-best / S-LMI/4 |
| primary | arxiv-nomic-768-normalized | W2 | A9-C | C-CLI / S-LMI/4 |
| primary | arxiv-nomic-768-normalized | W2 | A9-C | CLI / S-LMI/4 |
| primary | coco-nomic-768-normalized | W1 | A9-B | DLI-best / S-LMI/4 |
| primary | coco-nomic-768-normalized | W1 | A9-C | C-CLI / S-LMI/4 |
| primary | coco-nomic-768-normalized | W1 | A9-C | CLI / S-LMI/4 |
| primary | coco-nomic-768-normalized | W2 | A9-B | DLI-best / S-LMI/4 |
| primary | coco-nomic-768-normalized | W2 | A9-C | C-CLI / S-LMI/4 |
| primary | coco-nomic-768-normalized | W2 | A9-C | CLI / S-LMI/4 |
| primary | dreams | W1 | A9-B | DLI-best / S-LMI/4 |
| primary | dreams | W1 | A9-C | C-CLI / S-LMI/4 |
| primary | dreams | W1 | A9-C | CLI / S-LMI/4 |
| primary | dreams | W2 | A9-B | DLI-best / S-LMI/4 |
| primary | dreams | W2 | A9-C | C-CLI / S-LMI/4 |
| primary | dreams | W2 | A9-C | CLI / S-LMI/4 |
| primary | imagenet-align-640-normalized | W1 | A9-B | DLI-best / S-LMI/4 |
| primary | imagenet-align-640-normalized | W1 | A9-C | C-CLI / S-LMI/4 |
| primary | imagenet-align-640-normalized | W1 | A9-C | CLI / S-LMI/4 |
| primary | imagenet-align-640-normalized | W2 | A9-B | DLI-best / S-LMI/4 |
| primary | imagenet-align-640-normalized | W2 | A9-C | C-CLI / S-LMI/4 |
| primary | imagenet-align-640-normalized | W2 | A9-C | CLI / S-LMI/4 |
| primary | landmark-nomic-768-normalized | W1 | A9-B | DLI-best / S-LMI/4 |
| primary | landmark-nomic-768-normalized | W1 | A9-C | C-CLI / S-LMI/4 |
| primary | landmark-nomic-768-normalized | W1 | A9-C | CLI / S-LMI/4 |
| primary | landmark-nomic-768-normalized | W2 | A9-B | DLI-best / S-LMI/4 |
| primary | landmark-nomic-768-normalized | W2 | A9-C | C-CLI / S-LMI/4 |
| primary | landmark-nomic-768-normalized | W2 | A9-C | CLI / S-LMI/4 |
| primary | llama-128-ip | W1 | A9-B | DLI-best / S-LMI/4 |

## Computed CI and rejection-count differences

All four computed discrepancies concern imagenet-align-640-normalized W2.
Each row has four unequal endpoints, covering both ordinary and adjusted CIs.
The point R agrees in every row.

| Contrast and metric | Independent 95% CI | Qdrant 95% CI | Independent Bonferroni CI | Qdrant Bonferroni CI | Rejected draws, independent / Qdrant |
|---|---|---|---|---|---:|
| DLI-best / HNSW / latency | [8.805302231376766, 9.039591896727256] | [8.787642300827946, 9.037733445854945] | [8.730070405304401, 9.143696086493108] | [8.716629865548605, 9.141421309903151] | 956 / 0 |
| DLI-best / HNSW / work | [38.00471522441874, 41.47705731668581] | [38.018223129689126, 41.45688890910988] | [37.233087668122806, 42.932958309717364] | [37.09345130778632, 42.68577519664456] | 956 / 870 |
| C-CLI / HNSW / work | [4.384549904828592, 4.734871930730964] | [4.38171550080545, 4.727313243669831] | [4.2981755658636995, 4.874003789196446] | [4.259589340733314, 4.86650810171796] | 956 / 870 |
| CLI / HNSW / work | [17.888996794452808, 19.43120730094908] | [17.891604173757308, 19.416872038211416] | [17.517856395287097, 20.257058305701445] | [17.48941695148205, 20.02586838848022] | 956 / 870 |

The latency row exhibits the known rule difference. The independent estimator
drops latency draws when work loses attainment and rejects 956 draws. The peer
keeps those latency draws and rejects zero. The three work rows also disagree
on rejected draws, 956 versus 870. This additional work-bootstrap discrepancy
remains unresolved beyond the confirmed latency-handling difference.
No reference analysis implementation was consulted or copied.

## Decision text and reporting labels

Among computed rows, the twelve final-decision mismatches are descriptive
(attainment below 80%) versus descriptive. They remain exact-string mismatches.
Available directional decision categories do not oppose one another.
Forty-four additional final-decision mismatches reflect blocked independent
estimates. Four A7.5 rows have no verdict in either output.

Forty-eight label mismatches reflect blocked independent tasks. Twenty other
label mismatches are the peer-only annotation, work only against HNSW: never
reported on its own (section 5.2). Strings were preserved without semantic rewriting.

## Every affected metric row

Every original field value and unequal endpoint is recorded in
[AGREEMENT_REPORT.json](agreement_2026_12_02/AGREEMENT_REPORT.json).
The following index covers every affected row. No discrepancy was omitted.

| Variant | Dataset | Workload | Family | Contrast / metric | Unequal fields |
|---|---|---|---|---|---|
| f16_query | llama-128-ip | W1 | A9-B | DLI-best / HNSW / latency | decision |
| f16_query | llama-128-ip | W1 | A9-B | DLI-best / HNSW / work | decision |
| f16_query | llama-128-ip | W1 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| f16_query | llama-128-ip | W1 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | agnews-mxbai-1024-euclidean | W1 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | agnews-mxbai-1024-euclidean | W1 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | agnews-mxbai-1024-euclidean | W2 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | agnews-mxbai-1024-euclidean | W2 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | arxiv-nomic-768-normalized | W1 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | arxiv-nomic-768-normalized | W1 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | arxiv-nomic-768-normalized | W1 | A9-C | C-CLI / HNSW / work | labels |
| primary | arxiv-nomic-768-normalized | W1 | A9-C | C-CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | arxiv-nomic-768-normalized | W1 | A9-C | CLI / HNSW / work | labels |
| primary | arxiv-nomic-768-normalized | W1 | A9-C | CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | arxiv-nomic-768-normalized | W2 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | arxiv-nomic-768-normalized | W2 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | arxiv-nomic-768-normalized | W2 | A9-C | C-CLI / HNSW / work | labels |
| primary | arxiv-nomic-768-normalized | W2 | A9-C | C-CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | arxiv-nomic-768-normalized | W2 | A9-C | CLI / HNSW / work | labels |
| primary | arxiv-nomic-768-normalized | W2 | A9-C | CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | coco-nomic-768-normalized | W1 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | coco-nomic-768-normalized | W1 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | coco-nomic-768-normalized | W1 | A9-C | C-CLI / HNSW / work | labels |
| primary | coco-nomic-768-normalized | W1 | A9-C | C-CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | coco-nomic-768-normalized | W1 | A9-C | CLI / HNSW / work | labels |
| primary | coco-nomic-768-normalized | W1 | A9-C | CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | coco-nomic-768-normalized | W2 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | coco-nomic-768-normalized | W2 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | coco-nomic-768-normalized | W2 | A9-C | C-CLI / HNSW / work | labels |
| primary | coco-nomic-768-normalized | W2 | A9-C | C-CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | coco-nomic-768-normalized | W2 | A9-C | CLI / HNSW / work | labels |
| primary | coco-nomic-768-normalized | W2 | A9-C | CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | dreams | W1 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | dreams | W1 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | dreams | W1 | A9-C | C-CLI / HNSW / work | labels |
| primary | dreams | W1 | A9-C | C-CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | dreams | W1 | A9-C | CLI / HNSW / work | labels |
| primary | dreams | W1 | A9-C | CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | dreams | W2 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | dreams | W2 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | dreams | W2 | A9-C | C-CLI / HNSW / work | labels |
| primary | dreams | W2 | A9-C | C-CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | dreams | W2 | A9-C | CLI / HNSW / work | labels |
| primary | dreams | W2 | A9-C | CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | imagenet-align-640-normalized | W1 | A9-B | DLI-best / HNSW / latency | decision |
| primary | imagenet-align-640-normalized | W1 | A9-B | DLI-best / HNSW / work | decision |
| primary | imagenet-align-640-normalized | W1 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | imagenet-align-640-normalized | W1 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | imagenet-align-640-normalized | W1 | A9-C | C-CLI / HNSW / work | decision, labels |
| primary | imagenet-align-640-normalized | W1 | A9-C | C-CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | imagenet-align-640-normalized | W1 | A9-C | CLI / HNSW / work | decision, labels |
| primary | imagenet-align-640-normalized | W1 | A9-C | CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | imagenet-align-640-normalized | W2 | A9-B | DLI-best / HNSW / latency | ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached |
| primary | imagenet-align-640-normalized | W2 | A9-B | DLI-best / HNSW / work | ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached |
| primary | imagenet-align-640-normalized | W2 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | imagenet-align-640-normalized | W2 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | imagenet-align-640-normalized | W2 | A9-C | C-CLI / HNSW / work | ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels |
| primary | imagenet-align-640-normalized | W2 | A9-C | C-CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | imagenet-align-640-normalized | W2 | A9-C | CLI / HNSW / work | ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels |
| primary | imagenet-align-640-normalized | W2 | A9-C | CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | landmark-nomic-768-normalized | W1 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | landmark-nomic-768-normalized | W1 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | landmark-nomic-768-normalized | W1 | A9-C | C-CLI / HNSW / work | labels |
| primary | landmark-nomic-768-normalized | W1 | A9-C | C-CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | landmark-nomic-768-normalized | W1 | A9-C | CLI / HNSW / work | labels |
| primary | landmark-nomic-768-normalized | W1 | A9-C | CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | landmark-nomic-768-normalized | W2 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | landmark-nomic-768-normalized | W2 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | landmark-nomic-768-normalized | W2 | A9-C | C-CLI / HNSW / work | labels |
| primary | landmark-nomic-768-normalized | W2 | A9-C | C-CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | landmark-nomic-768-normalized | W2 | A9-C | CLI / HNSW / work | labels |
| primary | landmark-nomic-768-normalized | W2 | A9-C | CLI / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | llama-128-ip | W1 | A9-B | DLI-best / HNSW / latency | decision |
| primary | llama-128-ip | W1 | A9-B | DLI-best / HNSW / work | decision |
| primary | llama-128-ip | W1 | A9-B | DLI-best / S-LMI4 / latency | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |
| primary | llama-128-ip | W1 | A9-B | DLI-best / S-LMI4 / work | R, ci95.lower, ci95.upper, ci_bonferroni.lower, ci_bonferroni.upper, decision, decision_before_bound_rule, resamples_not_reached, labels, attained_share, upper_bound_batches |

## Evidence hashes

| Derived file | SHA-256 |
|---|---|
| [AGREEMENT_REPORT.json](agreement_2026_12_02/AGREEMENT_REPORT.json) | b83ca09d5e2285178e1caf20da7716f2887bcbeb4131b9d272fa58d7f7e09bd0 |
| [AGREEMENT_SUMMARY.json](agreement_2026_12_02/AGREEMENT_SUMMARY.json) | cd1a96fd2c19ea8190640479c9943d08f0e21aa2575f07cff992dbf814eb63eb |
| [INDEPENDENT_RUNTIME.json](agreement_2026_12_02/INDEPENDENT_RUNTIME.json) | cce57a38f73d2737e2d88556abb6908532a9839f1ef8663b82e1bd6f4f8de0ed |
| [PROVENANCE.json](agreement_2026_12_02/PROVENANCE.json) | 0492a420bb78e8aa00a084019dce65c3a73b2f254d5024e0a4733c7d0ef8036b |
| [independent_normalized.json](agreement_2026_12_02/independent_normalized.json) | a3c327c874978f2316d707586c8e8df7cfb3ea3caefcd8b0b22c9e2dfef8623b |
| [peer_normalized.json](agreement_2026_12_02/peer_normalized.json) | 631b0201758029260c54fa851c2618df5ef4a13f45969826220f8a05d9d63fe3 |

Original independent output SHA-256 is c51641dd222539e9c4cef798ea027d7efbb158888ed0da9670a65f5f34902aa3.
Original peer output SHA-256 is 4bea05cd9ecc7a251ef9e15bfce1169a8e00a175a9d4b4a04afbfee5fb0b685c.

## Author decisions required

Resolve the static-work monotonicity admission guard, the latency-draw rule
against the frozen text, the additional work rejection-count discrepancy,
and a common reporting vocabulary. The raw outputs, all mismatches and both
unchanged estimators are preserved for that review. No subsequent A9 analysis
or scientific result publication was started.
