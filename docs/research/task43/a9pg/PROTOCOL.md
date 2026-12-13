# A9-PG dataset and validation freeze, 13 December 2026

The author froze the Qdrant dataset scope and authorized seven validation jobs.
This supersedes the cosine subset proposal in the 13 December draft. The reference
is Qdrant 95b02a441, final_benchmark/results/RESULTS_A9_CROSS_DATASET.md and
PREREGISTRATION.md A9 including amendments and C1. Use the actual prepared subsets
and both original plans pinned in inputs-a9.sha256 under $ROOT/a9-20261130.
No redraw, metric conversion, alternate queries or silent exclusions.

| Dataset | Rows | Dimension | Metric |
|---|---:|---:|---|
| imagenet-align-640-normalized | 1000000 | 640 | cosine |
| arxiv-nomic-768-normalized | 1000000 | 768 | cosine |
| landmark-nomic-768-normalized | 760757 | 768 | cosine |
| coco-nomic-768-normalized | 282360 | 768 | cosine |
| dreams | 499000 | 1024 | cosine |
| agnews-mxbai-1024-euclidean | 769382 | 1024 | Euclidean |
| llama-128-ip | 256921 | 128 | inner product |

One validation job per dataset on build 26336463. Verify pinned metadata and
all listed files, corpus and panel shapes, test panel identity, W1 insert-only
and W2 constant-R seed 20261206, baseline plus 20 updates, one-based live sets
and digests, gold and tie membership. Exercise halfvec on synthetic known
answers of each dimension in a disposable PostgreSQL instance. Validate the
cosine DLI operator class registration. No test-panel performance measurements,
no maintenance or deletes in the SQL fixture, no primary admission from a
validation pass. Any failed gate stops progression and requires reporting.
Keep output checksums and job IDs. Use one hour per job including margin
for staging, checksums and replay. No retries without authorization.

The five cosine datasets are candidates for E1, DLI-best, HNSW m=16, S-LMI/4,
CLI and exploratory C-CLI. AG News and llama stay pending a separate native
build decision, including controls and the llama f16q sensitivity. No benchmark
runs for either on this build. Keep the original A9-A/B/C sizes 14/56/70.
Before primary submission freeze PostgreSQL gold semantics, grids, maintenance
(including control VACUUM after every delete batch), static delta implementation,
window projections and agreement gates separately.
