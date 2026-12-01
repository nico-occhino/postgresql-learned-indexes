# PostgreSQL chapter tables and figure data

Frozen PostgreSQL evidence only. Blank means unavailable. Recall, selectivity and shares are fractions.
Work is vectors scored and W90 denotes work at mean Recall@30 = 0.90.
A nominal 50K budget can score a different number of vectors.
Latency comparisons follow the scope of each source study.
W1 CLI-I was not run under frozen Option A. The three failed original W2 jobs are excluded.
The 10.12M temporal data do not contain a same-node control sweep.

| CSV | Rows | Scope |
|---|---:|---|
| [baseline_02.csv](baseline_02.csv) | 7 | Synthetic 10K benchmark. Build measures repeat across settings for the same index. |
| [static_frontiers.csv](static_frontiers.csv) | 140 | All measured static sweep points. Match latency within a corpus, representation and panel. |
| [static_matched.csv](static_matched.csv) | 30 | Frozen validation-selected configurations evaluated on the test panel. |
| [static_builds.csv](static_builds.csv) | 9 | Recorded index build and relation sizes. Backend RSS is distinct from whole-job PBS memory. |
| [temporal_10m_frontiers.csv](temporal_10m_frontiers.csv) | 40 | Full temporal E1 curves. Use the gold column to distinguish stored SQL and official gold. |
| [space_maintenance.csv](space_maintenance.csv) | 49 | Descriptive. Some complete archived windows cover prefixes only. No addition across overlapping prefixes. |
| [page_footprint.csv](page_footprint.csv) | 26 | Descriptive, derived from logged page counts. Aggregate and component rows overlap. |
| [shift_ids_ood_frontiers.csv](shift_ids_ood_frontiers.csv) | 1360 | Descriptive IDS/OOD sweep curves. PostgreSQL rows only. |
| [shift_by_batch.csv](shift_by_batch.csv) | 120 | Confirmatory MQ and descriptive IDS/OOD. MQ retains the publication rounding. |
| [insert_only_matched.csv](insert_only_matched.csv) | 4 | Warm matched-recall comparison. Default HNSW first-point estimate is an upper bound. |
| [dli_best_pilot.csv](dli_best_pilot.csv) | 5 | Accepted validation pilot only. Constant-R is the post-fix arm. |
| [imbalance_trigger.csv](imbalance_trigger.csv) | 3 | Frozen 8× threshold. Rerouting and trainer cost are paired on the registered stream. |
| [filter_work.csv](filter_work.csv) | 4 | Local shared fixture. Exact work is for qualifying rows. |
| [filter_latency.csv](filter_latency.csv) | 4 | Exploratory warm server-side fixture. First DLI point at or above 90% recall. |
| [sustained_maintenance.csv](sustained_maintenance.csv) | 5 | The five counterbalanced same-node pairs. Peak backlogs are rounded as published. |
| [cli_contrasts.csv](cli_contrasts.csv) | 18 | Registered CLI contrasts. W90 is vectors scored at 0.90 recall. R50 is Recall@30 at 50K. |
| [cli_by_batch.csv](cli_by_batch.csv) | 366 | Per-contrast series. Reference rows repeat across contrasts. Filter by eligibility and the metric-specific joint flag. |
| [cli_maintenance_by_batch.csv](cli_maintenance_by_batch.csv) | 165 | Gate-admitted windows only. Training can be contained in preparation. Times describe different hosts. |
| [temporal_300k.csv](temporal_300k.csv) | 15 | Held-out pre-update values. Controls and native E1/E1R ran separately on one local host. |
| [temporal_300k_control_builds.csv](temporal_300k_control_builds.csv) | 3 | Incremental pgvector and frozen-LMI control build and ingest measurements. |

Every row gives the source path and exact commit. Markdown-sourced rows retain report rounding.

| Source path | Source commit | SHA-256 |
|---|---|---|
| docs/research/CLI_PG_PRIMARY_ADMISSION.json | 84f5f32b204effad372bc42a692cb0cbd61b88fd | 89933575726c27162d26ac204f3d486b030d4d673a8dd967336ee65994cf46a8 |
| docs/research/CLI_PG_PRIMARY_ANALYSIS.json | 84f5f32b204effad372bc42a692cb0cbd61b88fd | d082cf37cf958060187fbf158bf8c8d16a07b49be9cdc362915abdd8b7543edd |
| docs/research/DLI_BEST_NATIVE_PILOT_RESULTS.md | b9381fdc285bfdfa7b3e605a73a06accce128fd1 | e054b9ef270401cb483c6b58c509d432dfe5e93c392c19082a1984a97143b1a8 |
| docs/research/DLI_E1_PAGE_FOOTPRINT.json | b0e6c11e0617baa402f8d947265158d6cc01c86b | 28145848d2dabcadff3b568bdeabc3d61c0385a20b952555ae01c506a203915b |
| docs/research/DLI_FINAL_COMPARISON.md | d4740c96ce2a845bd3809cc187811051922f132f | 2d9fc68e014bfacac5ff14345cf2f8b8a9326dd2387a8040f5f95ca1d33fec29 |
| docs/research/DLI_IMBALANCE_TRIGGER_RESULTS.md | 92e245204af18521ee14319edb914e76bca26845 | 810434978eb93cb3788a0a32173958995ee8c0ddf01af7c7207e1e76a9b4f147 |
| docs/research/DLI_SUSTAINED_MAINTENANCE_RESULTS.md | 578cf1654a576ba9380d33cd5849100b76de1404 | d9a14558626aa3ec728b2d120778465772c52dad30f64e60881d1b2958e62b45 |
| docs/research/FILTER_FIXTURE_PG_RESULTS.md | 04863dfa39481ffb20603b5a06e582af843bd0c8 | 0cdeef0b74fc10d47fc1c37a657f8ca9d59782c52664d91cf495e4a0dcc9c512 |
| docs/research/PG_SPACE_MAINTENANCE.json | 1506e60aaae81b9c634f15580102382dfb2407f4 | a85722a093bcc1974e34a155166806485d9957189fc0b5beea3880dd79eeaeeb |
| docs/research/Q7_WARM_FILTER_LATENCY.md | 8bed7864a1a3b99f2fead4d2c083ebe8156830cf | 8ea9ac58a404bab4b270734ecadbaee8b861c34c9212e0909c22c5748eb9a8d3 |
| docs/research/R3_INSERT_ONLY_RESULTS.md | 7d25cd11774594561de7655549cf3a73c47f6995 | 3673aa6365d4205f21d271a15cb61125df216a2bb6252acf0db3e83ddd88cfb7 |
| docs/research/R3_SHIFT_IDS_ANALYSIS.json | b9381fdc285bfdfa7b3e605a73a06accce128fd1 | 52bde73660d6d0172cbc6d7414aeb548a45266130e77c96eb39a254d56c940f4 |
| docs/research/R3_SHIFT_MQ_RESULTS.md | eb3381b59ff71e79a461c9223f3b4065fa49045c | 153edd5ada6c32eb8d202e580204e598b0489b95df810d28d5898b0b18141cc0 |
| docs/research/R3_SHIFT_OOD_ANALYSIS.json | b9381fdc285bfdfa7b3e605a73a06accce128fd1 | 18520869df6515369972e5351418d23d65831308eb27c1c296db9b872f211651 |
| experiments/baseline_02_manifest.json | ab05e2fe0f82d38c2ede7ed54ef5dd0dbbe5fb1d | 5136024553848950c203834b49a3245d2d555f40e4b8d3363514ce9ef8ba4e86 |
| native/dli/experiments/verified_temporal_quality10m.json | 1a63b16ce9d019e25fcdc841be450f30373ad7c0 | fe0d2621f25a00fcfe6ece09170b0739bea3d5c8d500d55145256ba618123850 |
| native/lmi/experiments/verified_sisap10m_full.json | 4c94905742d7f33a8ff8991e0db211bea4aa1e8b | d4df263e4274bada0b4a95bada0ebd6b1bd0f4b5095d5f56758d3c4d8cc02c43 |
| native/lmi/experiments/verified_sisap300k.json | ad8c7e2d5f4ded97aac6ccb2a26af5a2fa0d179e | 91e6ebf4e30ed84c84a70042ff7862917e12fa7e6e3179243311b293031ec6d7 |
