# PostgreSQL learned-index research status

## 2026-11-26

- **Frozen R3, Insert-only:** job 25998622 was running at 01:34:27 on elmu1-1. Peak reported memory at that check was 37,775,116 KiB against 64 GiB. It covers batches 0–5. Validate the full archive, matching plan, distinct live IDs at HNSW ef=30 and resource envelope before releasing windows 1–5.
- **Frozen R3, Shift MQ:** all four windows passed. Retraining gained 10.31 pp Recall@30. The protocol and release remain c6dbf0c and 888adc8. The separate topology diagnostic is at b706f84.
- **Imbalance trigger:** preregistration commit 7dedbad is published through research tip 6671888. The independent inputs were generated before policy evaluation. The 60K development check and native trigger smoke passed. Full-scale study awaits a rehearsed window runner and a resource bound.
- **Engineering:** branch engineering/dli-planner-20261124 is published at b8fcd24. Job 25932555 previously passed bounded native verification at ede0f45. The unlocked worker needs the full restore gate and a separately preregistered sustained-load run.
- **Conditional work:** the 10.12M same-node comparison waits for Insert-only acceptance. Filtered-search design may proceed independently of the frozen runner.

Both GitHub branch tips matched their local SHAs after a normal fast-forward push. All new work is in the WSL checkouts.
