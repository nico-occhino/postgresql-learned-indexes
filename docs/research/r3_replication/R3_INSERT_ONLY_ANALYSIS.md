# R3 Insert-only analysis preparation

The frozen phase-3 workload compares E1 with IVFFlat and default HNSW,
with a smaller HNSW graph as a sensitivity arm. This analysis runs
only once all six PostgreSQL windows have passed independent validation.
It reads the fixed test panel and retains named-arm settings and
per-batch build, maintenance and storage ledgers.

Within a window, compare warm server latency at the first measured
crossing of 90% recall. Treat the first HNSW setting as an upper bound
when it already exceeds 90%, and retain its observed recall. Exclude
other values outside the measured range from matched-cost ratios.
For PostgreSQL and Qdrant E1, use scored vectors on the first 13 shared
settings with the same test queries. A separate paired ±2 pp TOST at
50K uses 90% intervals, with a stream-wide pass requiring every batch.
No cross-engine latency comparison is computed. Per-batch ratios use
10,000 shared query-index bootstrap draws across arms and settings,
and show excluded draws and upper-bound draws. Curves preserve the
measured p50/p95, means and recall per setting.

## Qdrant reference

The author cancelled job 25859945 after E1C completed. E1 has all 21
batch rows, its live-ID ledger and summary. The raw E1 bundle was
independently hashed on storage and verified after transfer to WSL.
The reduced WSL copy differs in its 21 query-row file checksums and
is retained separately. The byte-identical E1 archive and 24-entry
manifest are under WSL research-admin 2026-11-26-pg-r3-insert-only.
Manifest SHA-256:
b2302c74ea41aa99af243644dd04ee331a6eae0520cf62f5ed77afc3f64e7995.

Qdrant provenance at a22fbc0de7c48c6212aca64fccd1476fe4dbd0dd:

| File, relative to research/dli/emma_path | SHA-256 |
|---|---|
| PBS_MANIFEST.json | 59358fed70606d6a7b49242e7009c30f7253f327d3b4238d75626d804826880d |
| RESULTS_PHASE3_PARTB.md | e444991e6b5cf481c383cfe23f5e4109b9288e5d1797cfe0265baa84b0a242b1 |

A known-answer check on the original Qdrant test rows reproduced
the previously reported Qdrant E1R gain over E1 of +0.53809524 pp at
50K across 21 batches. This is a reference check. It produces no
PostgreSQL result.

After accepting every Insert-only window:

```bash
python -m native.dli.experiments.analyze_r3_insert_only \
  --postgres <six-verified-archives> \
  --qdrant <verified-qdrant-e1-directory> \
  --qdrant-manifest <QDRANT_E1.SHA256>
```

[Preregistered workload and acceptance gates](PREREGISTRATION_R3_REPLICATION.md)
