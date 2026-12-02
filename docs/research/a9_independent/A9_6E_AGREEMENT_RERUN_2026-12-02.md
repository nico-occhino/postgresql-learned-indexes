# A9.6e independent agreement rerun — 2 December 2026

## Outcome

The single authorised rerun passed the frozen A9.6d agreement rule. All 150 normalized comparisons agree with the unchanged Qdrant output. Every R value and confidence-interval endpoint agrees within the required 1e-9 relative tolerance. All decisions, labels, rejection counts, and compared metadata fields match. There are no remaining mismatches.

This rerun followed sight of the Qdrant peer output, as A9.6e explicitly records. It is not blind. The Qdrant estimator was not changed, and the PostgreSQL analyzer was not tuned after this rerun.

## Frozen ruling and analyzer fixes

The author’s ruling is pinned to Qdrant repository, branch research/final-benchmark-20261126, commit acb9e878b562923f3f929d8c19bcd0a3085b0186, file research/dli/final_benchmark/PREREGISTRATION.md, SHA-256 a057add53534735015295640d58baba830d0c40f682efdcba0c42ee408522ac8.

The independent analyzer fix is PostgreSQL commit 6af6c081874f542428ab9db8de4d1de4dfcc35ce. It implements the three A9.6e instructions:

- Per-query work drops are allowed in the estimate. Static-LMI widening can cause these; W@0.90 is interpolated from batch-mean curves, while archive gates remain a separate admission check.
- Work bootstrap draws follow analyze_final.ratio: resamples draw batches in order and stop drawing immediately when either arm loses attainment in a batch.
- Latency bootstrap holds the point selected from the full panel fixed and uses its own seed-20261204 generator. Latency resamples are not rejected for work non-attainment.
- The two descriptive decision wordings normalize to one value. The A9-C HNSW caution is normalized as a reporting label on both sides.

The frozen Qdrant analyzer at commit 82d5cff00ab463a064c98ded26a0df201d23e9c4 was unchanged.

## Rerun provenance

| Item | Verified value |
|---|---|
| MetaCentrum job | 26211610.pbs-m1.metacentrum.cz |
| PBS result | exit 0, walltime 00:26:28 |
| Independent analyzer | 6af6c081874f542428ab9db8de4d1de4dfcc35ce |
| Analyzer source SHA-256 | be2aa6e04bae18274d4014332f83329c02b93d06189078566a368d1cba0de3f0 |
| Driver source SHA-256 | 188a35e590c9746e639fc73be2ec02ac59190facfce01ff6d172a2f7ee8627a7 |
| Frozen input list SHA-256 | 78acc0832519d8cc5672d90495d71ae5a8f2dcfdc9c5c9cabbb523b64984ba8c |
| Runtime | Python 3.12.15, NumPy 1.26.4, six workers |
| Bootstrap | 10,000 resamples, seed 20261204 |
| Completed analyzer tasks | 118, zero task errors |
| Result JSON SHA-256 | 01a0c945a09e95c24cecc752365ac8e7df6c642be3a337d36c9520387865a93d |
| Output checksum-manifest SHA-256 | 881655f8fbb4f09a88358b4394754dfc312d4859262ae0f499ef46765becd1f3 |
| Result archive checksums | Pass |

The result and checksum manifest remain at the immutable MetaCentrum stage under $ROOT/postgresql-cli-replication-20261129/independent-a96e-rerun-20261202.8oftnmS6. The raw run data remain on MetaCentrum and were not copied to the local repository.

The peer file was read only after the rerun completed. Its SHA-256 is 4bea05cd9ecc7a251ef9e15bfce1169a8e00a175a9d4b4a04afbfee5fb0b685c, matching the pinned output. Its analysis archive checksum manifest also passed. Peer job 26210329 completed with the unchanged analyzer commit 82d5cff00ab463a064c98ded26a0df201d23e9c4.

The comparison used normalization only, followed by the committed compare.py and report_agreement.py. It did not recalculate either estimator. The normalized independent file hash is d9be39fad39531bf4f12a9028620b9f644107a117f5a14ad6a4ec85d59c01b93; the normalized peer file hash is 631b0201758029260c54fa851c2618df5ef4a13f45969826220f8a05d9d63fe3. The complete comparison report hash is 6613ceb9deed6e5374552c7a27b43ad217f8ca5e0b30bff46c12dd8a293f5ebe and the compact comparison summary hash is 3b10739d41d614092a77980d432250743f32ce16f8afe117cb02670a25d90ea1. Both remain in the read-only MetaCentrum comparison stage. A compact derived summary is tracked beside this report.

## Agreement counts

| Field group | Matching | Mismatching |
|---|---:|---:|
| R and 95% / Bonferroni interval endpoints | 750 | 0 |
| Decision fields, including pre-bound decisions | 300 | 0 |
| Reporting labels | 150 | 0 |
| resamples_not_reached | 150 | 0 |
| Attainment and upper-bound metadata | 450 | 0 |
| Family A9-A summary | Match | No difference |

The 300 decision fields include 129 null pairs where the optional pre-bound decision is absent on both sides. The five numeric values per comparison are R, two 95% interval endpoints, and two Bonferroni interval endpoints. The frozen family sizes remain A9-A 14, A9-B 56, and A9-C 70.

## Verification

The 27 local unittest cases pass. The synthetic reference-trace fixture also passed on both local NumPy 2.2.6 and target NumPy 1.26.4. For its 10,000 draws it matched the reference draw-for-draw: 14,975 work-draw calls, 5,025 rejected work resamples, and 20,000 latency-draw calls with zero rejections. Its trace evidence SHA-256 is e5015fe73e263599de285cdd4af49e8e68df5624cfd7dc7655abf87a02028c1f.

No A9 primary result was modified, no threshold or input changed, no third comparison run was made, and no new MetaCentrum job was submitted.
