# Independent A12 cross-check — 2026-12-04

**Agreement gate: failed.** Of 1,061 field and key checks, 11 numerical fields differ by more than 1e-9 relative. All arise in the W1 seed 20261201 HNSW test cell, including the downstream DLI-best/HNSW break-even. All 57 cell keys, 45 available comparison keys and their labels agree. The maximum relative difference is 0.0032327449979670294. The three W3 seed 20261205 IVF comparisons are unavailable because the IVF run failed its completeness gate; they are not treated as successful results.

The independent implementation aggregated integer hit counts and divided by 30,000, computed fixed-work recall from batch mean curves, chose the first budget at mean G1 >= 0.90, calculated per-batch timed medians and averaged them, and calculated maintenance directly from the batch ingestion ledger. It checked checksums for every read row file and required 1,000 paired, distinct query IDs per panel and budget. W3 covers batches 0–19 for search and 1–19 for post-build maintenance; other workloads cover 1–20. Values are descriptive secondaries, not new experiments. No job was submitted.

## Every numerical mismatch

All rows below refer to W1, seed 20261201, test panel, HNSW except the final DLI-best/HNSW comparison. Values are independent computation / Qdrant A12 reference. SC and AC are seconds.

| Field | Independent | Reference |
|---|---:|---:|
| G1 recall at W@0.90 | 0.9239933333333333 | 0.9258166666666667 |
| Source recall at W@0.90 | 0.920335 | 0.9221550000000003 |
| SC | 0.000314430925 | 0.0003134144500000001 |
| AC, QF 0.001 | 0.4512195407605556 | 0.4512185242855556 |
| AC, QF 0.01 | 0.04540494190855556 | 0.045403925433555564 |
| AC, QF 0.1 | 0.004823482023355557 | 0.004822465548355557 |
| AC, QF 1 | 0.0007653360348355556 | 0.0007643195598355557 |
| AC, QF 10 | 0.00035952143598355553 | 0.00035850496098355564 |
| AC, QF 100 | 0.00031893997609835553 | 0.00031792350109835564 |
| AC, QF 1000 | 0.0003148818301098355 | 0.0003138653551098356 |
| DLI-best/HNSW QF* | 0.030674811769681388 | 0.03066717770864493 |

## Diagnosis

At batch 3, HNSW budget 30, the archived 1,000 queries have exactly 27,000 G1 hits out of 30,000: mathematically the mean is exactly 0.90. Integer aggregation chooses budget 30 under the stated >= 0.90 rule. The reference forms a 1,000-by-budget Float64 array and takes its axis-0 mean; on the recorded NumPy runtime the same column yields 0.8999999999999974, so it chooses the next budget, 45. A separate one-dimensional NumPy mean yields 0.9000000000000001. The observed axis-dependent rounding accounts for the changed threshold selection and the downstream fields. This is a numerical boundary discrepancy; do not silently change a published estimator or call the two outputs in agreement. The choice of canonical handling requires an explicit research decision.

## Provenance and reproducibility

- Qdrant inputs and rules: commit `b0912f021e12f080949ab0f0a5311360c19faea5`; preregistration SHA-256 `05759a84b60abad78618a13c23ff56e298f432edc3667f73e50389d58244b5b2`; 39-run input manifest SHA-256 `8a2e0b9766dd9ae190b8d9b0f3afc32e61943f6d939430205c435d3cc1e3aba9`.
- Reference `A12.json` SHA-256 `cd8db76569dbe91fdf43e8af49459f6a13c7f9c1b9bafba215779b42ad7d4dba`.
- Independent result SHA-256 `389f2ffd164c276b85e596b081da3f69cf8d95b9b6a3e1f352d6e993d4f76fb1`; comparison SHA-256 `7136b47e5547c3a09b69497317266f412283764207f0dc4e04722d20d18e0e25`. The independent result was completed before the reference was opened; the subsequent diagnostic inspected the reference implementation and rows without modifying either.
- Independent script SHA-256 `748e40d12269a3020d1f5e14e27cf69abf990e8e00c340a42e37683ef53461c4`; comparator SHA-256 `6c005cd9bb3b17b3c831cfd7a25c13c4c6468e2c62d195348654fbc7c75d4882`. The comparator was corrected after first use to omit the explicitly unavailable IVF comparisons; no numerical estimator was changed.
- MetaCentrum Python 3.13.5, NumPy 2.2.4 for the diagnostic; the independent estimator uses the Python standard library. Raw data and detailed independent result remain on MetaCentrum; only the small comparison summary is tracked.
- Reproduce with `python a12_independent.py --root "$ROOT" --inputs <frozen-inputs.json> --output <new-independent.json>` then `python a12_compare.py <new-independent.json> <A12.json> <comparison.json>`. Inputs and output paths must point to the verified archives and a new destination. `python -m unittest test_a12_independent` exercises the four fixed-work endpoint cases.
