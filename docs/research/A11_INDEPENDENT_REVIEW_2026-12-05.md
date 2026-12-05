# A11 independent estimator audit, 5 December 2026

Status: **comparison pending**. This rule mapping was written before accepting the output of independent job 26296303. The Qdrant run rows and repository are read-only.

## Frozen source and inputs

The rule source is `research/dli/final_benchmark/PREREGISTRATION.md` at Qdrant commit `0c625c7aeb3607e38ff9495960f8ddfef3551b49`, file SHA-256 `16e829b1ffb0b8db3416f380129844a22271cbb26b098236f008ce3210061058`. The frozen 22-part input manifest is `research/dli/final_benchmark/a10/a11_inputs.json` at the same commit, SHA-256 `b1155861a4a53031f4963466706d2db5d3f6be4f0d7c72cb853d9673f55d07f8`. The registered A11 output is job 26295335, admitted 22/22, with `A11.json` and `gates/admission.json` passing its `SHA256SUMS` check. Its values are a comparison target, not a source for estimator changes.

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
