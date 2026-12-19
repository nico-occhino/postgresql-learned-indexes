# A9-PG: results on other datasets, released 16 December 2026

W1 and W2 at seed 20261206, 1,000 queries per batch, batches 1–20, one server. Rules, families and estimator are the
[frozen ones](primary/FREEZE_2026-12-13.md) with the [analysis note](primary/ANALYSIS_NOTE_2026-12-15.md).

**Agreement.** Two separate analyzers gave the same 120 decisions, and 17,725 numbers agree within 5e-15 relative
([record](primary/A9_ANALYSIS_2026-12-16.md)). `a9.json` `2386125d…`, Qdrant `A9_PG_independent.json` `8439974e…`.

## Summary

- **DLI-best against E1:** the claim of at least 10% less work holds in 5 of 10 cells: ArXiv W1 and W2, COCO W1, DreaMS W2,
  Landmark W2. It fails in the other five. On ImageNet DLI-best does 3–5% more work.
- **DLI-best against HNSW:** worse in all nine decided cells, with 9–45 times the work and 13–29 times the latency.
- **DLI-best against S-LMI/4:** less work in 8 of 10 cells and lower latency in 9 of 10. ImageNet is the exception: more work
  on both workloads, and higher latency on W1.
- **CLI:** less work than DLI-best in 9 of 10 cells and than S-LMI/4 in 9 of 10. ImageNet W1 is the exception in both. Worse
  than HNSW in all nine decided cells, with 6–18 times the work.
- **C-CLI (exploratory):** less work than CLI, DLI-best and S-LMI/4 in all ten cells. Worse than HNSW in all nine decided
  cells, with 3–8 times the work.

## How to read the tables

- Each ratio is arm X over arm Y at the first setting that reaches 0.90 recall. Below 1 means X is cheaper.
- Intervals are 95% paired bootstrap intervals, as the frozen rule requires. Bonferroni intervals are in `a9.json`.
- *Supported* needs a ratio of at most 0.90 and an interval below 1. *Better* needs the interval below 0.95, *worse* above 1.05.
- † HNSW already reaches 0.90 at its smallest setting in some batches. Its true cost may be lower, so the ratio shown may
  be too small. This cannot reverse a *worse* decision.
- *Descriptive*: fewer than 80% of batches reach 0.90 in both arms. No claim follows.
- Total work for S-LMI/4 includes scanning its delta table. *Index work only* leaves that out. There S-LMI/4 does less work
  than DLI-best in every cell, so the advantage of DLI-best comes from the delta that S-LMI/4 accumulates between rebuilds.
- Jobs ran on several AMD processor models. Read single-server latency with that in mind.

## DLI-best against E1 (A9-A, confirmatory, family 14)

| Dataset | Workload | Total work X/Y [95% CI] | Decision |
|---|---|---:|---|
| ArXiv | W1 | 0.860 [0.853, 0.867] | supported |
| COCO | W1 | 0.880 [0.871, 0.890] | supported |
| DreaMS | W1 | 0.954 [0.947, 0.963] | not supported |
| ImageNet | W1 | 1.053 [1.035, 1.070] | not supported |
| Landmark | W1 | 0.998 [0.989, 1.007] | not supported |
| ArXiv | W2 | 0.736 [0.731, 0.742] | supported |
| COCO | W2 | 1.003 [0.999, 1.007] | not supported |
| DreaMS | W2 | 0.590 [0.586, 0.596] | supported |
| ImageNet | W2 | 1.033 [1.031, 1.036] | not supported |
| Landmark | W2 | 0.764 [0.759, 0.770] | supported |

## DLI-best against HNSW (A9-B, family 56)

| Dataset | Workload | Total work X/Y [95% CI] | Decision | Latency X/Y [95% CI] | Decision |
|---|---|---:|---|---:|---|
| ArXiv | W1 | 24.0 [23.8, 24.3] † | worse | 29.0 [28.7, 29.2] † | worse |
| COCO | W1 | 20.3 [19.9, 20.7] | worse | 24.4 [24.2, 24.5] | worse |
| DreaMS | W1 | 44.7 [44.1, 45.4] † | worse | 26.8 [26.6, 27.0] † | worse |
| ImageNet | W1 | 51.4 [49.7, 53.9] | descriptive | 81.6 [80.4, 82.9] | descriptive |
| Landmark | W1 | 24.4 [24.1, 24.7] † | worse | 22.2 [22.0, 22.4] † | worse |
| ArXiv | W2 | 8.629 [8.534, 8.738] † | worse | 13.1 [13.0, 13.2] † | worse |
| COCO | W2 | 18.2 [17.9, 18.3] † | worse | 19.8 [19.7, 19.9] † | worse |
| DreaMS | W2 | 13.0 [12.9, 13.1] † | worse | 17.2 [17.1, 17.3] † | worse |
| ImageNet | W2 | 21.1 [20.5, 21.8] | worse | 15.8 [15.5, 16.0] | worse |
| Landmark | W2 | 11.2 [11.1, 11.3] † | worse | 16.8 [16.6, 16.9] † | worse |

## DLI-best against S-LMI/4 (A9-B, family 56)

| Dataset | Workload | Total work X/Y [95% CI] | Decision | Latency X/Y [95% CI] | Decision | Index work only |
|---|---|---:|---|---:|---|---:|
| ArXiv | W1 | 0.247 [0.244, 0.250] | better | 0.229 [0.229, 0.230] | better | 4.61 |
| COCO | W1 | 0.659 [0.648, 0.671] | better | 0.272 [0.272, 0.273] | better | 1.67 |
| DreaMS | W1 | 0.571 [0.562, 0.580] | better | 0.136 [0.136, 0.136] | better | 51.14 |
| ImageNet | W1 | 1.458 [1.433, 1.482] | worse | 1.481 [1.480, 1.483] | worse | 4.11 |
| Landmark | W1 | 0.270 [0.266, 0.273] | better | 0.171 [0.171, 0.171] | better | 9.61 |
| ArXiv | W2 | 0.157 [0.155, 0.159] | better | 0.096 [0.095, 0.096] | better | 6.16 |
| COCO | W2 | 0.708 [0.702, 0.713] | better | 0.178 [0.177, 0.178] | better | 3.40 |
| DreaMS | W2 | 0.321 [0.318, 0.325] | better | 0.086 [0.086, 0.086] | better | 23.57 |
| ImageNet | W2 | 1.643 [1.635, 1.651] | worse | 0.783 [0.782, 0.784] | better | 8.54 |
| Landmark | W2 | 0.205 [0.203, 0.207] | better | 0.117 [0.117, 0.117] | better | 10.52 |

## CLI against DLI-best (A9-C, family 70)

| Dataset | Workload | Total work X/Y [95% CI] | Decision |
|---|---|---:|---|
| ArXiv | W1 | 0.747 [0.738, 0.756] | better |
| COCO | W1 | 0.654 [0.642, 0.666] | better |
| DreaMS | W1 | 0.288 [0.282, 0.295] | better |
| ImageNet | W1 | 1.475 [1.441, 1.506] | worse |
| Landmark | W1 | 0.382 [0.376, 0.388] | better |
| ArXiv | W2 | 0.738 [0.729, 0.744] | better |
| COCO | W2 | 0.424 [0.419, 0.429] | better |
| DreaMS | W2 | 0.702 [0.692, 0.712] | better |
| ImageNet | W2 | 0.510 [0.504, 0.517] | better |
| Landmark | W2 | 0.547 [0.542, 0.553] | better |

## CLI against HNSW (A9-C, family 70)

| Dataset | Workload | Total work X/Y [95% CI] | Decision |
|---|---|---:|---|
| ArXiv | W1 | 18.0 [17.7, 18.2] † | worse |
| COCO | W1 | 13.3 [13.0, 13.5] | worse |
| DreaMS | W1 | 12.9 [12.6, 13.2] † | worse |
| ImageNet | W1 | 89.2 [86.2, 93.2] | descriptive |
| Landmark | W1 | 9.317 [9.164, 9.476] † | worse |
| ArXiv | W2 | 6.364 [6.295, 6.424] † | worse |
| COCO | W2 | 7.721 [7.589, 7.782] † | worse |
| DreaMS | W2 | 9.128 [8.998, 9.269] † | worse |
| ImageNet | W2 | 10.8 [10.5, 11.1] | worse |
| Landmark | W2 | 6.120 [6.045, 6.190] † | worse |

## CLI against S-LMI/4 (A9-C, family 70)

| Dataset | Workload | Total work X/Y [95% CI] | Decision | Index work only |
|---|---|---:|---|---:|
| ArXiv | W1 | 0.185 [0.182, 0.187] | better | 3.44 |
| COCO | W1 | 0.431 [0.423, 0.440] | better | 1.09 |
| DreaMS | W1 | 0.165 [0.160, 0.169] | better | 14.69 |
| ImageNet | W1 | 2.151 [2.110, 2.184] | worse | 6.06 |
| Landmark | W1 | 0.103 [0.101, 0.105] | better | 3.66 |
| ArXiv | W2 | 0.115 [0.114, 0.117] | better | 4.53 |
| COCO | W2 | 0.300 [0.296, 0.303] | better | 1.43 |
| DreaMS | W2 | 0.225 [0.222, 0.229] | better | 16.51 |
| ImageNet | W2 | 0.839 [0.828, 0.848] | better | 4.36 |
| Landmark | W2 | 0.112 [0.111, 0.113] | better | 5.73 |

## C-CLI against DLI-best (A9-C, family 70, exploratory)

| Dataset | Workload | Total work X/Y [95% CI] | Decision |
|---|---|---:|---|
| ArXiv | W1 | 0.345 [0.341, 0.351] | better |
| COCO | W1 | 0.191 [0.188, 0.195] | better |
| DreaMS | W1 | 0.110 [0.107, 0.112] | better |
| ImageNet | W1 | 0.190 [0.184, 0.196] | better |
| Landmark | W1 | 0.176 [0.173, 0.179] | better |
| ArXiv | W2 | 0.527 [0.521, 0.532] | better |
| COCO | W2 | 0.171 [0.167, 0.174] | better |
| DreaMS | W2 | 0.420 [0.411, 0.427] | better |
| ImageNet | W2 | 0.181 [0.177, 0.185] | better |
| Landmark | W2 | 0.281 [0.277, 0.284] | better |

## C-CLI against HNSW (A9-C, family 70, exploratory)

| Dataset | Workload | Total work X/Y [95% CI] | Decision |
|---|---|---:|---|
| ArXiv | W1 | 8.298 [8.169, 8.456] † | worse |
| COCO | W1 | 3.874 [3.801, 3.959] | worse |
| DreaMS | W1 | 4.899 [4.790, 5.008] † | worse |
| ImageNet | W1 | 5.430 [5.251, 5.643] | descriptive |
| Landmark | W1 | 4.299 [4.226, 4.376] † | worse |
| ArXiv | W2 | 4.548 [4.500, 4.591] † | worse |
| COCO | W2 | 3.117 [3.036, 3.160] † | worse |
| DreaMS | W2 | 5.465 [5.336, 5.570] † | worse |
| ImageNet | W2 | 3.808 [3.724, 3.910] | worse |
| Landmark | W2 | 3.143 [3.095, 3.184] † | worse |

## C-CLI against S-LMI/4 (A9-C, family 70, exploratory)

| Dataset | Workload | Total work X/Y [95% CI] | Decision | Index work only |
|---|---|---:|---|---:|
| ArXiv | W1 | 0.085 [0.084, 0.087] | better | 1.59 |
| COCO | W1 | 0.126 [0.124, 0.129] | better | 0.32 |
| DreaMS | W1 | 0.063 [0.061, 0.064] | better | 5.53 |
| ImageNet | W1 | 0.277 [0.270, 0.284] | better | 0.78 |
| Landmark | W1 | 0.048 [0.047, 0.048] | better | 1.68 |
| ArXiv | W2 | 0.082 [0.082, 0.083] | better | 3.23 |
| COCO | W2 | 0.121 [0.118, 0.123] | better | 0.57 |
| DreaMS | W2 | 0.135 [0.131, 0.138] | better | 9.84 |
| ImageNet | W2 | 0.297 [0.291, 0.304] | better | 1.54 |
| Landmark | W2 | 0.058 [0.057, 0.058] | better | 2.92 |

## C-CLI against CLI (A9-C, family 70, exploratory)

| Dataset | Workload | Total work X/Y [95% CI] | Decision |
|---|---|---:|---|
| ArXiv | W1 | 0.462 [0.456, 0.469] | better |
| COCO | W1 | 0.292 [0.287, 0.299] | better |
| DreaMS | W1 | 0.380 [0.372, 0.389] | better |
| ImageNet | W1 | 0.129 [0.125, 0.133] | better |
| Landmark | W1 | 0.461 [0.455, 0.469] | better |
| ArXiv | W2 | 0.715 [0.709, 0.720] | better |
| COCO | W2 | 0.404 [0.395, 0.411] | better |
| DreaMS | W2 | 0.599 [0.588, 0.606] | better |
| ImageNet | W2 | 0.354 [0.347, 0.361] | better |
| Landmark | W2 | 0.514 [0.507, 0.519] | better |

## Not available, and disclosures

- **AG News and Llama:** only HNSW ran, because this build does not support their distances in the other arms. There is no
  comparison. On Llama W2, HNSW never reaches 0.90. Llama W1 HNSW is incomplete and excluded
  ([diagnostic](primary/LLAMA_DIAGNOSTIC_2026-12-15.md)). Family sizes keep all seven datasets.
  *Added 19 December:* a later build ran all arms on both datasets, as a [follow-up](METRICS_PG_RESULTS.md).
- **ImageNet W1, HNSW:** misses 0.90 in batches 1–6, so its comparisons are descriptive (14 of 20 batches). On 2,217 of
  10,000 resamples one arm missed the target in a batch; these are rejected and counted. ImageNet W2 has 204.
- **S-LMI/4 empty replies** count as recall 0, an author decision taken on 15 December after the rows existed.
- **Reruns** are listed in `not_admitted` of the input list and in the [manifest](TASK43_FEASIBILITY_MANIFEST.md).
