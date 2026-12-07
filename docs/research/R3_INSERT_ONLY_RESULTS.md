# Frozen R3 Insert-only results

All six windows passed independent validation. At the final 1M snapshot,
both HNSW configurations reached the 0.90 Recall@30 target with lower
mean warm server latency than E1 on the same node. Fixed-centroid IVFFlat
was faster than E1 in batches 0–9 and slower in batches 10–20. In the
cross-engine comparison, E1 passed the frozen ±2 percentage point
Recall@30 equivalence test at 50K in all 21 snapshots.

## Final 1M snapshot, batch 20

Job 26041873 on turin30 compared the four PostgreSQL arms on the same
live IDs, test queries, validation queries and node. The table uses
interpolation within measured recall brackets. Default HNSW already
reached 90.1767% at the cheapest supported ef_search of 30, so its
latency and ratio are upper bounds at the target. Intervals use the
same query draws across arms, 10,000 resamples, seed 20261121.

| PostgreSQL arm | Mean warm latency at 0.90 | Ratio to E1, paired 95% CI | Index bytes |
|---|---:|---|---:|
| E1 | 31.651 ms | 1.000 reference | 3,991,576,576 |
| IVFFlat | 46.802 ms | 1.479 [1.384, 1.564] | 1,638,924,288 |
| Default HNSW | ≤2.164 ms | upper-bound estimate 0.068 [0.064, 0.074] | 2,031,820,800 |
| Small HNSW (m=4) | 10.474 ms | 0.331 [0.286, 0.392] | 2,035,122,176 |

Default HNSW used the first-point upper-bound rule in 20 of 21 snapshots.
Small HNSW had a measured bracket in each snapshot. Its final interval
excludes 236 bootstrap draws without paired target costs. The latency
figures apply to warm queries and the frozen configurations during
growth. They do not estimate service-level latency or a 10.12M
bulk-build result.

The final E1 work at mean R@30 = 0.90 was 28,582.14 scores in PostgreSQL
and 29,101.51 in Qdrant, ratio 0.982 [0.928, 1.037]. The equal-weight
PostgreSQL minus Qdrant recall difference at nominal 50K was −0.104 pp
over all batches, with per-batch point estimates −0.540 to +0.443 pp.
All 21 paired 90% intervals lay inside the frozen ±2 pp equivalence
margin. This supports equivalence for that endpoint on this stream.
Cross-engine work uses actual scored vectors. Probe counts and
ef_search are settings. The pgvector arms do not supply comparable
scored-vector counters here.

At batch 20, measured maintenance and build intervals were 16.441 s E1,
2.508 s IVFFlat, 227.408 s default HNSW, 77.295 s small HNSW. These are
final growth-window inputs for the separate 10.12M resource gate.
They do not measure graph spill or full-corpus bulk build.

## Provenance and validation

- PostgreSQL jobs 25998622, 26041853, 26041859, 26041860, 26041867 and
  26041873. Frozen protocol c6dbf0c and native source 888adc8. All
  late-window jobs exited 0. Remote manifests and Windows copies verified.
- All six independent validators passed the plan and live-set ledgers,
  named scans and known-answer gates. All 21 test panels match the
  pinned Qdrant plans and query-byte hashes.
- Qdrant E1 reference is the complete arm from job 25859945, which the
  author canceled after E1C. The E1 reference manifest SHA-256 is
  b2302c74ea41aa99af243644dd04ee331a6eae0520cf62f5ed77afc3f64e7995.
- The full curves, per-batch matched contrasts, percentiles and ledgers
  are in Windows Research-Results/2026-11-27-pg-r3-and-trigger,
  INSERT_ONLY_PRIMARY_ANALYSIS.json. SHA-256
  8b061aefa6ffd96f0a7abcb14a3694890c416391ede701d2d5536e6fbd4cd413.
- The separate same-node 10.12M experiment still requires a complete
  updated projection within the author's 40 h admission bound.

[Frozen analysis guide](r3_replication/R3_INSERT_ONLY_ANALYSIS.md)
