# A11 independent estimator audit, 5 December 2026

> **DLI-best latency superseded, 23 December 2026.** The Qdrant runs behind it built a full hit for every scored vector (`materialize_topk: false`).
> The corrected rerun gives the same work and recall, but DLI-best is about 5x (W1) and 3x (W2) faster. The four CLI and C-CLI ratios against DLI-best below must not be cited; the other six are unaffected.
> The rerun result is not released: the Qdrant side's second analysis is pending (Qdrant preregistration, A17). The agreement recorded here is about arithmetic and still stands.

Status: **AGREE**. The rule mapping below was committed as `b352752` before accepting the output of independent job 26296303. The Qdrant run rows and repository were read-only.

## Frozen source and inputs

The rule source is `research/dli/final_benchmark/PREREGISTRATION.md` at Qdrant commit `0c625c7aeb3607e38ff9495960f8ddfef3551b49`, file SHA-256 `16e829b1ffb0b8db3416f380129844a22271cbb26b098236f008ce3210061058`. The frozen 22-part input manifest is `research/dli/final_benchmark/a10/a11_inputs.json` at the same commit, SHA-256 `b1155861a4a53031f4963466706d2db5d3f6be4f0d7c72cb853d9673f55d07f8`. The registered A11 output is job 26295335, admitted 22/22, with `A11.json` and `gates/admission.json` passing its `SHA256SUMS` check. `A11.json` SHA-256 is `30f48a39ed4b0514f540c4a52f2909af8fd658303a6950d99e4e8b249c50fe63`. Its values were a comparison target, never a source for estimator changes.

## Rule-to-code audit

| Independent implementation step or correction | Frozen clause requiring it |
|---|---|
| Treat an omitted query range as the entire 0–999 panel, merge split parts per batch, reject overlapping or incomplete query IDs before selecting a knob. Fix commit `0130cbc`. | A11 “Runs” fixes the test panel for W1/W2; A11 “Measured per batch” defines values for every query and knob. Primary §5 pairs by batch and query. The 22-part manifest represents those 1,000-query panels; its unsplit entries omit the optional range. |
| Exclude budget 0 from HNSW selection. Fix commit `48c45d0`. | A11 “Grids” specifies HNSW ef 30–2,048 and learned budgets 1,000–2,000,000. A11 “Gates per job” says HNSW exact search is a separate known-answer row. It is not a selectable ef setting. |
| Select the first positive grid point at mean G1 recall ≥ 0.90 by integer hits: `S*10 >= 9*k*n`. Fix commit `48c45d0`. | A11 “Estimands” says “first crossing”; primary §4 defines mean Recall@30 = 0.90; C1 defines the exact integer comparison for that frozen threshold. |
| Interpolate descriptive per-arm W@0.90 between the two bracketing batch-mean recall/work grid points; at a first-point crossing use that point's work. Fix commit `48c45d0`. | Primary §4 “Primary” requires linear interpolation, never extrapolation, and records the bracket. A11 “Estimands” uses each arm's W@0.90 grid point for latency; the interpolated W is a work estimate, not the latency setting. |
| Take per-batch median of the *timed* rows at the first qualifying grid point, over eligible batches 1–20. Original code retained this rule; excluding budget 0 corrected its selected point. | A11 “Estimands” specifies latency at the W@0.90 grid point (first crossing); A11 “Measured per batch” specifies the timed `Collection::search` pass. Primary §4 “Secondary” uses the measured configuration nearest above 0.90, with no interpolation of settings. Primary §4 marks W1/W2 batch 0 descriptive. |
| Form `R = mean_t latency_X / mean_t latency_Y`; resample paired query IDs within each batch 10,000 times using seed 20261204 restarted per comparison. | A11 “Estimands” defines the ratio and invokes primary §5. Primary §5 “Uncertainty” specifies paired (batch, query), batch-stratified query bootstrap, 10,000 resamples and seed 20261204. |

No estimator decision in this audit is justified by reading `A11.json` or an analyzer implementation. The first completed independent comparison, job 26296022, exposed two implementation errors: it selected HNSW's budget-zero exact row as a search knob and reported selected-grid work as interpolated W@0.90. Its output is preserved as **DISAGREE**, not accepted. The preceding job 26295993 stopped while parsing an omitted optional query range, before reading run rows. Both attempts remain in the history. Three known-answer selection tests passed before job 26296303 was submitted.

## Acceptance check to finish

For all ten workload/pair comparisons: compare R, ordinary and Bonferroni CI endpoints to relative tolerance `1e-9`; compare attained and not-attained batches, attained share, and each per-batch X/Y timed median exactly. Compare all eight descriptive per-arm mean W and mean latency values at the same tolerance. Record every mismatch; do not adjust the estimator without another frozen clause.

## Independent result and acceptance

The corrected numerical job **26296303** exited 0 in 2:18. Its immutable stage is `a10-20261202/analysis/a11-independent-48c45d0/` under the research storage root; stage `SHA256SUMS` SHA-256 is `cbaa7860cc23e269dae96510b1e1f22939ae7da1921f8ebb62e470aab1bc8fa0`. Its derived JSON SHA-256 is `601051d1e8be36acd3b6b2ddb111828277795dbe41739665f0d68acafad6c483`. Stage inputs and derived JSON passed their checksum checks. The independent computation used `tools/a11_independent.py` at PostgreSQL commit `48c45d0`, 10,000 resamples and seed 20261204. **All 66 numerical fields agree** to `1e-9` relative; the maximum observed relative difference is `2.1067029491275268e-14`. This includes R, both endpoints of both CIs for ten comparisons, and eight arms' descriptive mean W and mean latency. The PBS job did not log its NumPy version; the login node reports 2.2.4, which does not establish the compute-node version.

The separate acceptance job **26296437** exited 0 in 1:56. Its immutable stage is `a10-20261202/analysis/a11-acceptance-23528c8/`; stage `SHA256SUMS` SHA-256 is `654b124c5bd41ae3f6d825ec27ca24323c8c3a2a0724fa4bf33a95746ec78218`. The acceptance JSON SHA-256 is `39d9a02ba7cde2b58445e02ec9113139ce4d856ccd6d1b02429a7effa3c1f202`. It checked **400 per-batch X/Y median values**, exact equality. All ten comparisons attain batches 1–20; none has a non-attained eligible batch. The attained sets, counts, shares and per-arm coverage agree. `tools/a11_acceptance.py` is at PostgreSQL commit `23528c8`; six local known-answer tests for selection and acceptance passed before its submission.

| Workload | Pair X/Y | R | 95% CI | Attained | Agreement |
|---|---|---:|---|---:|---|
| W1 | CLI / DLI-best | 1.154438 | [1.144853, 1.164531] | 20/20 | AGREE |
| W1 | CLI / HNSW | 46.391963 | [46.218836, 46.514390] | 20/20 | AGREE |
| W1 | C-CLI / DLI-best | 0.382031 | [0.379031, 0.386907] | 20/20 | AGREE |
| W1 | C-CLI / HNSW | 15.352195 | [15.306019, 15.466899] | 20/20 | AGREE |
| W1 | C-CLI / CLI | 0.330924 | [0.329796, 0.333710] | 20/20 | AGREE |
| W2 | CLI / DLI-best | 1.631258 | [1.619958, 1.649810] | 20/20 | AGREE |
| W2 | CLI / HNSW | 21.711027 | [21.544233, 21.962842] | 20/20 | AGREE |
| W2 | C-CLI / DLI-best | 0.902106 | [0.899995, 0.904188] | 20/20 | AGREE |
| W2 | C-CLI / HNSW | 12.006476 | [11.957161, 12.049568] | 20/20 | AGREE |
| W2 | C-CLI / CLI | 0.553013 | [0.546801, 0.556786] | 20/20 | AGREE |

Bonferroni intervals also agree, and are preserved at full precision in the reference and independent JSON files. All ten registered labels are `descriptive (A11)` with `status=ok`; A11 has no decision family. The HNSW work counter is zero in these A11 runs, so its descriptive mean W of zero is a missing-counter artifact, not zero search work. The jobs used different AMD EPYC models across parts and arms (7543, 9454, 9474F, 9554 and 9555); A11 does not normalize host speed. The comparisons are descriptive production-path latency on this host mix, not controlled same-node latency or throughput.
