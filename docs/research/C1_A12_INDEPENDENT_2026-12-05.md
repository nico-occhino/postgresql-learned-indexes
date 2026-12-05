# C1 and A12 independent recomputation, 5 December 2026

Status: **rule change committed before recomputation; comparison pending author approval for one PBS job**.

## Frozen rule and implementation

Qdrant `research/dli/final_benchmark/PREREGISTRATION.md` at commit `0c625c7aeb3607e38ff9495960f8ddfef3551b49` has SHA-256 `16e829b1ffb0b8db3416f380129844a22271cbb26b098236f008ce3210061058`. Its §C1 defines the 0.90 first-crossing comparison on the integer sum of G1 hits: `10*S >= 9*k*n`. This fixes a floating-point boundary error without moving the preregistered target. Primary §4 defines interpolation of W@0.90 between bracketing points; §5 defines paired, batch-stratified query bootstrap (10,000 resamples, seed 20261204). §A12 defines the secondary recall, search, maintenance, amortized-cost and translation estimands.

The independent A9 analyzer now keeps integer G1 hits from the retained rows and applies §C1 to both full-panel and bootstrap first crossings. It computes the interpolation fraction from integer hit sums and clamps a boundary crossing at the target. It leaves the frozen resample draw order, family sizes and decisions intact. The independent A12 analyzer now keeps the integer G1 hit sum alongside the displayed recall fraction and uses §C1 when selecting the first grid point for its A12.1b source/G1 recall and SC. Its 50K interpolation, maintenance, AC and break-even formulas are unchanged.

The C1 rule change and this evidence note were committed as PostgreSQL `b37c53f` before the corrected peer files were opened. Before recomputation, 17 A9 known-answer tests and five A12 tests passed. A later translation-coverage change (`0a59b52`) raised the A12 count to six passing tests. Each suite includes a 27,000-of-30,000 exact-boundary check. The corrected peer outputs and keyed diffs are comparison targets only; they were not used to choose this rule or change either estimator. All attempts, including failed ones, will be recorded below.

The read-only Qdrant `C1_CENSUS_CHECK.md` is pinned at commit `2b27acb8e`, SHA-256 `7d9baa2434d12a442adde5e64ce1481b48a47c4c304a859edace35c58d3c2aa5`. It reports one boundary cell: W1/20261201 HNSW, batch 3, ef 30. The present pass still recomputes from the admitted rows; the census is not substituted for that work.

## Prepared, unsubmitted pass

The immutable input stage to submit is `postgresql-cli-replication-20261129/c1-a12-independent-f2cbdf4/` under the research storage root. Its pushed source commit is `f2cbdf43bdd53bb9298ccf7115332f1a4c008c93`; `SHA256SUMS` SHA-256 is `d69092e23ef74b5259048a67fbd34bc40ce5d5c609b04dbfcb4bb1a80d1bae14`, and every staged input passed `sha256sum -c`. Its frozen A12 input manifest SHA-256 is `8a2e0b9766dd9ae190b8d9b0f3afc32e61943f6d939430205c435d3cc1e3aba9`; the prior independently admitted A9 execution manifest SHA-256 is `72cfd89b3749a6ba2b25fe9f0c528f610298c7d238d1f1f56bad940c6e48f216`. The comparison targets are corrected `A12.json` (`27cc1ff106bac2d5ae6cddc4f231d62f1da14fb33ddf09ddd1e3e013513a6caa`), `primary_W1W2.json` (`62fc1ce8099b6d19c1f64e3950db6429a8847a91adccafc4463d068be60b6657`) and `a9_analysis.json` (`d59ad457ce43f5af9749d602c30b4f019d534f6a782a6e1ff54f8058da19789a`). The earlier stage `c1-a12-independent-3da0d7e` was not submitted; it is superseded because its wrapper did not turn an A12 JSON mismatch into a nonzero job exit. The corrected wrapper does.

`C1_PASS.pbs` is syntax-checked but **not submitted**. It requests one node, 4 CPUs, 32 GiB and 4 h, using the previously validated Python 3.12/NumPy 1.26.4 environment. It will recompute all 39 A12 runs, the affected primary W1 DLI-best/HNSW comparison, and the admitted A9 imagenet comparisons. Only derived JSON and logs are written; raw run files stay untouched. All three checks run even if one comparison disagrees, and the job exits nonzero after recording such a disagreement. No PostgreSQL Task 4.3 job is included.

## Attempts and comparison

Pending. Acceptance requires every affected value to agree within `1e-9` relative and every decision and label to agree. The comparison will cover primary W1/20261201 HNSW latency R and CIs, A9 imagenet CIs and `resamples_not_reached`, and the complete A12.4 cross-check including A12.1a/b, SC, MC, AC, QF* and the translation table.
