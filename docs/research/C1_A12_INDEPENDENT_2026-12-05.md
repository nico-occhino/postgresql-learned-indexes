# C1 and A12 independent recomputation, 5 December 2026

Status: **rule change committed before recomputation; comparison pending**.

## Frozen rule and implementation

Qdrant `research/dli/final_benchmark/PREREGISTRATION.md` at commit `0c625c7aeb3607e38ff9495960f8ddfef3551b49` has SHA-256 `16e829b1ffb0b8db3416f380129844a22271cbb26b098236f008ce3210061058`. Its §C1 defines the 0.90 first-crossing comparison on the integer sum of G1 hits: `10*S >= 9*k*n`. This fixes a floating-point boundary error without moving the preregistered target. Primary §4 defines interpolation of W@0.90 between bracketing points; §5 defines paired, batch-stratified query bootstrap (10,000 resamples, seed 20261204). §A12 defines the secondary recall, search, maintenance, amortized-cost and translation estimands.

The independent A9 analyzer now keeps integer G1 hits from the retained rows and applies §C1 to both full-panel and bootstrap first crossings. It computes the interpolation fraction from integer hit sums and clamps a boundary crossing at the target. It leaves the frozen resample draw order, family sizes and decisions intact. The independent A12 analyzer now keeps the integer G1 hit sum alongside the displayed recall fraction and uses §C1 when selecting the first grid point for its A12.1b source/G1 recall and SC. Its 50K interpolation, maintenance, AC and break-even formulas are unchanged.

Before recomputation, 17 A9 known-answer tests and five A12 tests passed. Each suite includes a 27,000-of-30,000 exact-boundary check. The corrected peer outputs and keyed diffs are comparison targets only; they were not used to choose this rule or change either estimator. All attempts, including failed ones, will be recorded below.

## Attempts and comparison

Pending. Acceptance requires every affected value to agree within `1e-9` relative and every decision and label to agree. The comparison will cover primary W1/20261201 HNSW latency R and CIs, A9 imagenet CIs and `resamples_not_reached`, and the complete A12.4 cross-check including A12.1a/b, SC, MC, AC, QF* and the translation table.
