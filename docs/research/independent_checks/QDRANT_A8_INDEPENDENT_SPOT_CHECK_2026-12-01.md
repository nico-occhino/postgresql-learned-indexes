# Independent Qdrant A8 work spot check — 2026-12-01

Peer inputs are `research/dli/final_benchmark/derived/primary_A8_cli.json`
and `primary_A8_cli_manifest.json` at Qdrant commit `b16249a43`.
The [derived evidence](../PG_INDEPENDENT_A8_SPOT_CHECK.json) pins both
input hashes, the six archive receipts, the paired plan hashes, and
each per-batch first crossing. Its SHA-256 is
`af781cbd6380ed1697e7c2e951ae7373ed303d27d98f35354184ecb0a0a3b147`.

The independent stdlib checker (`spot.py` in the analysis-only
`postgresql-cli-replication-20261129/a8-spot-20261201.Rpsb8ARu` directory,
SHA-256 `896d4a7ca9fbf0f70b35780a436958fdd7f6bd15634065d27535671e4e2495ea`)
streamed raw rows in-place. It checked the completion markers and hashed
the consumed row files and plan receipts against `SHA256SUMS`. It
verified 1,000 unique query ordinals per evaluated budget and batch,
averaged G1 Recall@30 and scored vectors, and took the first linear
crossing of 0.90. A first grid point already at target was retained as
an upper bound, including five W4 HNSW batches. Each arm mean uses only
the 20 jointly attained, registered batches. R is numerator mean
divided by denominator mean. This check covers point estimates.

| Workload, panel, seed | Contrast | Numerator W@0.90 | Denominator W@0.90 | Recomputed R | Published R | Absolute error |
|---|---|---:|---:|---:|---:|---:|
| W2, test, 20261201 | C-CLI / CLI | 3433.282161 | 5682.179993 | 0.604219184349670 | 0.604219184349668 | 2.55e−15 |
| W3, IDS, 20261205 | CLI / DLI-best | 12409.479598 | 52290.734407 | 0.237316988158497 | 0.237316988158500 | 2.16e−15 |
| W4, test, 20261201 | C-CLI / HNSW | 4898.542487 | 5593.856707 | 0.875700387711917 | 0.875700387711928 | 1.04e−14 |

All three meet the absolute tolerance of 1e−9. Raw rows stayed on
MetaCentrum.
