# PostgreSQL learned-index research status

## 2026-11-26

- **Frozen R3, Insert-only:** job 25998622 was running at 01:34:27 on elmu1-1. Peak reported memory at that check was 37,775,116 KiB against 64 GiB. It covers batches 0–5. Validate the full archive, matching plan, distinct live IDs at HNSW ef=30 and resource envelope before releasing windows 1–5.
- **Frozen R3, Shift MQ:** all four windows passed. Retraining gained 10.31 pp Recall@30. The protocol and release remain c6dbf0c and 888adc8. The separate topology diagnostic is at b706f84.
- **Imbalance trigger:** preregistration commit 7dedbad is published through research tip 6671888. The independent inputs were generated before policy evaluation. The 60K development check and native trigger smoke passed. Full-scale study awaits a rehearsed window runner and a resource bound.
- **Engineering:** branch engineering/dli-planner-20261124 is published at b8fcd24. Job 25932555 previously passed bounded native verification at ede0f45. The unlocked worker needs the full restore gate and a separately preregistered sustained-load run.
- **Conditional work:** the 10.12M same-node comparison waits for Insert-only acceptance. Filtered-search design may proceed independently of the frozen runner.

Both GitHub branch tips matched their local SHAs after a normal fast-forward push. All new work is in the WSL checkouts.

- **Trigger study submitted:** job 26000095 covers batches 0–2, same-node E1/E1R/trigger. Staging source c9d290202c7d8f4ae0483f1bd5f1d25d631d794f, preregistration 7dedbad, AM source 888adc8, deployment SHA-256 f30fc57a1d692c2a39ab9d959b8a96de1b3752577481fd360c24253a63002f70. Stage stage-trigger-c9d2902.Zb1t6wqA. Request 8 AMD CPUs, 96 GiB RAM, 80 GiB SSD, 24 h. Local same-inner checks passed 3,672 rows on a two-batch window and 1,836 on a nonzero window with the complete ingestion prefix. Validate this first archive before staging later windows.
- **Engineering local gate passed:** 32 offline tests, 34 native/corruption checks, recycling modes 15/17/19/21, and the original stopped 125K restore with three further publications, exact query, and WAL recovery. The native source is unchanged from the bounded verification. Release vector.so SHA-256 61aaee53adc02d0e6ff3a98b042320e0c72c4a025a1f5b12ceb8b9f5cdc3722e. Job 25932555 and the local gate are verified again in the WSL research-admin engineering archive.
- **Engineering pre-data designs:** 591081b records the paced mixed-load study and the materialized-candidate filtering contract. Qdrant concurrency reference is pinned by commit and SHA-256 in the maintenance protocol. The filtered implementation remains at design scope.
