# PostgreSQL results freeze inventory — draft

Prepared 30 November 2026 for the 20 December results freeze. This
inventory records the latest evidence-bearing revision of each report
on its owning branch. It also identifies interim and failed evidence.
The archive table gives paths relative to the MetaCentrum
`lmi-metacentrum/` research root. SHA-256 in that table fingerprints the
checksum manifest itself. Its named files are verified separately
before data admission. Legacy archives use `ARTIFACTS.SHA256`.
No raw archives were copied during this audit.

## Reports, revisions and derived evidence

| Report | Exact document commit | Job archives | Scope |
|---|---|---|---|
| [`Baseline_01_Exact_Search.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/ab05e2fe0f82d38c2ede7ed54ef5dd0dbbe5fb1d/baseline/Baseline_01_Exact_Search.md) | `ab05e2fe0f82d38c2ede7ed54ef5dd0dbbe5fb1d` | None | Local SQL baseline; no cluster archive. |
| [`Baseline_02_pgvector.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/ab05e2fe0f82d38c2ede7ed54ef5dd0dbbe5fb1d/baseline/Baseline_02_pgvector.md) | `ab05e2fe0f82d38c2ede7ed54ef5dd0dbbe5fb1d` | None | Local 10K benchmark. |
| [`CLIP.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/f17a9f428f9abdc1e225332495430a323552a22d/native/lmi/experiments/CLIP.md) | `f17a9f428f9abdc1e225332495430a323552a22d` | None | Local CLIP preflight. |
| [`SISAP300K.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/ad8c7e2d5f4ded97aac6ccb2a26af5a2fa0d179e/native/lmi/experiments/SISAP300K.md) | `ad8c7e2d5f4ded97aac6ccb2a26af5a2fa0d179e` | None | Local static halfvec and Float32. |
| [`SISAP10M_METACENTRUM.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/4c94905742d7f33a8ff8991e0db211bea4aa1e8b/native/lmi/experiments/SISAP10M_METACENTRUM.md) | `4c94905742d7f33a8ff8991e0db211bea4aa1e8b` | 25749156, 25751324 | Static preflight and full-scale run. |
| [`DLI_FINAL_COMPARISON.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/d4740c96ce2a845bd3809cc187811051922f132f/docs/research/DLI_FINAL_COMPARISON.md) | `d4740c96ce2a845bd3809cc187811051922f132f` | None | Local 300K temporal comparison. |
| [`dli_10m/DLI_10M_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/612dbebcf62cb562013904870960e397e6fdd739/docs/research/dli_10m/DLI_10M_RESULTS.md) | `612dbebcf62cb562013904870960e397e6fdd739` | 25794264 | Single-level DLI. |
| [`DLI_10M_QUALITY_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/b0e6c11e0617baa402f8d947265158d6cc01c86b/docs/research/DLI_10M_QUALITY_RESULTS.md) | `b0e6c11e0617baa402f8d947265158d6cc01c86b` | 25859979, 25840511, 26041873, 25940234, 26077003, 26077010 | Temporal quality and descriptive space/maintenance. |
| [`architecture/DLI_POSTING_RECLAMATION.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/d4970a543bbf09edc9a8514da29aebae5a18ac54/docs/research/architecture/DLI_POSTING_RECLAMATION.md) | `d4970a543bbf09edc9a8514da29aebae5a18ac54` | 25828450, 25840511 | Local controlled reclamation and full-scale failure/success receipts. Check manifest scope before comparison. |
| [`r3_replication/R3_PILOT_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/cb1831aebf4663fa1cf2a14371a694c1ead1be4c/docs/research/r3_replication/R3_PILOT_RESULTS.md) | `cb1831aebf4663fa1cf2a14371a694c1ead1be4c` | 25889138, 25893679, 25893680 | Historical failed pilot attempts are indexed separately. |
| [`r3_replication/R3_FIRST_WINDOW_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/67353ce15b3071d8442c866cd2ab9b7c8d308f9d/docs/research/r3_replication/R3_FIRST_WINDOW_RESULTS.md) | `67353ce15b3071d8442c866cd2ab9b7c8d308f9d` | 25998622, 26000095 | Interim checkpoint. Hash from the report. |
| [`R3_INSERT_ONLY_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/7d25cd11774594561de7655549cf3a73c47f6995/docs/research/R3_INSERT_ONLY_RESULTS.md) | `7d25cd11774594561de7655549cf3a73c47f6995` | 25998622, 26041853, 26041859, 26041860, 26041867, 26041873 | Frozen R3 results. Derived JSON hash from the report. |
| [`R3_SHIFT_MQ_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/eb3381b59ff71e79a461c9223f3b4065fa49045c/docs/research/R3_SHIFT_MQ_RESULTS.md) | `eb3381b59ff71e79a461c9223f3b4065fa49045c` | 25910367, 25940231, 25940232, 25940234 | Confirmatory MQ. Derived JSON hash from the report. |
| [`r3_replication/R3_SHIFT_IDS_OOD_FIRST_WINDOWS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/b9381fdc285bfdfa7b3e605a73a06accce128fd1/docs/research/r3_replication/R3_SHIFT_IDS_OOD_FIRST_WINDOWS.md) | `b9381fdc285bfdfa7b3e605a73a06accce128fd1` | 26074823, 26074824 | Interim first windows. See the completed descriptive report below. |
| [`r3_replication/R3_SHIFT_IDS_OOD_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/b9381fdc285bfdfa7b3e605a73a06accce128fd1/docs/research/r3_replication/R3_SHIFT_IDS_OOD_RESULTS.md) | `b9381fdc285bfdfa7b3e605a73a06accce128fd1` | 26074823, 26076991, 26076996, 26077003, 26074824, 26077006, 26077008, 26077010 | Descriptive IDS/OOD. |
| [`DLI_IMBALANCE_TRIGGER_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/92e245204af18521ee14319edb914e76bca26845/docs/research/DLI_IMBALANCE_TRIGGER_RESULTS.md) | `92e245204af18521ee14319edb914e76bca26845` | 26000095, 26041878, 26041881, 26041906, 26074473, 26074818, 26074822 | Frozen trigger verdict. Derived JSON hash from the report. |
| [`DLI_BEST_NATIVE_PILOT_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/b9381fdc285bfdfa7b3e605a73a06accce128fd1/docs/research/DLI_BEST_NATIVE_PILOT_RESULTS.md) | `b9381fdc285bfdfa7b3e605a73a06accce128fd1` | 26074467, 26074469, 26077108 | Three accepted validation jobs. Two failed Constant-R attempts retained separately. |
| [`r3_replication/DLI_BEST_CONSTANT_R_FAILURE_26074468.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/d56aeff582686fc14a385f84a4b3c398aeee9fe8/docs/research/r3_replication/DLI_BEST_CONSTANT_R_FAILURE_26074468.md) | `d56aeff582686fc14a385f84a4b3c398aeee9fe8` | 26074468 | Failure evidence, excluded from results. |
| [`r3_replication/DLI_BEST_CONSTANT_R_TID_AUDIT.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/d56aeff582686fc14a385f84a4b3c398aeee9fe8/docs/research/r3_replication/DLI_BEST_CONSTANT_R_TID_AUDIT.md) | `d56aeff582686fc14a385f84a4b3c398aeee9fe8` | 26074838, 26077108 | Failure diagnosis and post-fix acceptance. |
| [`DLI_SUSTAINED_MAINTENANCE_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/578cf1654a576ba9380d33cd5849100b76de1404/docs/research/DLI_SUSTAINED_MAINTENANCE_RESULTS.md) | `578cf1654a576ba9380d33cd5849100b76de1404` | 26001647, 26074419, 26074463, 26074464, 26074465 | Counterbalanced pairs. Derived JSON hash from the report. |
| [`r3_replication/DLI_SHIFT_TOPOLOGY_REPLAY.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/b706f84d2c446009b4feb502bd6a4c6c4f244e77/docs/research/r3_replication/DLI_SHIFT_TOPOLOGY_REPLAY.md) | `b706f84d2c446009b4feb502bd6a4c6c4f244e77` | 25910367, 25940231, 25940232, 25940234 | Derived diagnostic used local capture ledgers and Qdrant reference. Listed jobs are original PostgreSQL schedule evidence. |
| [`FILTER_FIXTURE_PG_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/04863dfa39481ffb20603b5a06e582af843bd0c8/docs/research/FILTER_FIXTURE_PG_RESULTS.md) | `04863dfa39481ffb20603b5a06e582af843bd0c8` | None | Local filtering fixture. The report pins raw JSONL SHA-256. |
| [`Q7_WARM_FILTER_LATENCY.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/8bed7864a1a3b99f2fead4d2c083ebe8156830cf/docs/research/Q7_WARM_FILTER_LATENCY.md) | `8bed7864a1a3b99f2fead4d2c083ebe8156830cf` | None | Local exploratory latency fixture. The report pins the raw archive digest. |
| [`dli_10m/DLI_10M_SAME_NODE_PROJECTION_1M.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/61b8a9124bb4752c928813db932fa83e5cadf87e/docs/research/dli_10m/DLI_10M_SAME_NODE_PROJECTION_1M.md) | `61b8a9124bb4752c928813db932fa83e5cadf87e` | 25998622, 26041853, 26041859, 26041860, 26041867, 26041873 | Resource projection. No 10.12M same-node run. |
| [`cli/CLI_PG_REPLICATION_RESULTS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/84f5f32b204effad372bc42a692cb0cbd61b88fd/docs/research/cli/CLI_PG_REPLICATION_RESULTS.md) | `84f5f32b204effad372bc42a692cb0cbd61b88fd` | 26131252, 26131253, 26132133, 26132134, 26132135, 26131259, 26159685, 26159687, 26159690, 26175253, 26175256, 26131260, 26159686, 26159688, 26159691, 26175254, 26175258, 26131261, 26159684, 26159689, 26175255 | Complete. W1 CLI-I was not run, frozen Option A. |
| [`cli/CLI_PG_WALLTIME_AUDIT_2026-11-30.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/e652df9a3abf651a0e4907973c8a7ef66965aec3/docs/research/cli/CLI_PG_WALLTIME_AUDIT_2026-11-30.md) | `e652df9a3abf651a0e4907973c8a7ef66965aec3` | 26131252, 26131253, 26132133, 26132134, 26132135, 26131259, 26131260, 26131261, 26159684, 26159685, 26159686, 26159687, 26159688, 26159689, 26159690, 26159691, 26131254, 26131255, 26131258 | Operational audit and three rejected original W2 archives. |
| [`cli/CLI_PG_W3_CONTINUATION_2026-11-30.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/03c21f36d0b02aa2d32f8bbb4170bc22270ebe43/docs/research/cli/CLI_PG_W3_CONTINUATION_2026-11-30.md) | `03c21f36d0b02aa2d32f8bbb4170bc22270ebe43` | 26159684, 26159685, 26159686, 26159687, 26159688, 26159689, 26159690, 26159691, 26175253, 26175254, 26175255, 26175256, 26175258 | Historical launch record. Final SHA-256 manifest receipts are indexed below. |
| [`architecture/DLI_SCALING_OPTIMIZATION.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/51ebbabaf8eeb565b48bbb214476f4a991510bec/docs/research/architecture/DLI_SCALING_OPTIMIZATION.md) | `51ebbabaf8eeb565b48bbb214476f4a991510bec` | 25820777 | Level-four rehearsal and scaling evidence. |
| [`r3_replication/DLI_BEST_NATIVE_REHEARSAL.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/fd4a7bad3ced79e3ffbb0454b0b7a13250d5135e/docs/research/r3_replication/DLI_BEST_NATIVE_REHEARSAL.md) | `fd4a7bad3ced79e3ffbb0454b0b7a13250d5135e` | 25998622, 25910367 | Local rehearsal from verified source plans; job IDs identify the source plans. |
| [`cli/CLI_PG_W3_CALIBRATION.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/963188fae9265bf0eb5325aa899af6ca355506ae/docs/research/cli/CLI_PG_W3_CALIBRATION.md) | `963188fae9265bf0eb5325aa899af6ca355506ae` | 26087302 | Bounded timing and correctness calibration. Excluded from primary results. |
| [`cli/CLI_PG_REPLICATION_READINESS.md`](https://github.com/nico-occhino/postgresql-learned-indexes/blob/9ff0b409cfae0fb834d4f004afdd81f9192de3b8/docs/research/cli/CLI_PG_REPLICATION_READINESS.md) | `9ff0b409cfae0fb834d4f004afdd81f9192de3b8` | 26087302 | Window-runner gate and proposed partition evidence. |

## Derived JSON

Tracked files were hashed from their Git blobs. For retained external
analyses the SHA-256 comes from the source report. A report with no
row here either has no discrete derived JSON recorded in Git or is
awaiting analysis. The known absent items are listed below.

| Report | JSON | SHA-256 | Location or verification |
|---|---|---|---|
| `Baseline_02_pgvector.md` | `experiments/baseline_02_manifest.json` | `5136024553848950c203834b49a3245d2d555f40e4b8d3363514ce9ef8ba4e86` | Git at `5150382a47ff` |
| `CLIP.md` | `native/lmi/experiments/verified_clip_10k.json` | `c1c2080aafa50245ec35fc282564c7c091b492637a78518a2c66fe3e4b2cbe4d` | Git at `5150382a47ff` |
| `SISAP300K.md` | `native/lmi/experiments/verified_sisap300k.json` | `91e6ebf4e30ed84c84a70042ff7862917e12fa7e6e3179243311b293031ec6d7` | Git at `5150382a47ff` |
| `SISAP10M_METACENTRUM.md` | `native/lmi/experiments/verified_sisap10m_preflight.json` | `64574c4e3c9380bfebba764481b0c9eb1d6c8523a325931977ac1f924f937092` | Git at `5150382a47ff` |
| `SISAP10M_METACENTRUM.md` | `native/lmi/experiments/verified_sisap10m_full.json` | `d4df263e4274bada0b4a95bada0ebd6b1bd0f4b5095d5f56758d3c4d8cc02c43` | Git at `5150382a47ff` |
| `DLI_FINAL_COMPARISON.md` | `native/dli/experiments/verified_temporal300k_exact.json` | `f83180ee1fcba281e99423e4a87acc01918f9413b807a0f604beab5a0b32847d` | Git at `5150382a47ff` |
| `DLI_FINAL_COMPARISON.md` | `native/dli/experiments/verified_temporal300k_ivfflat.json` | `77a0827887f31c7a7563728dc0ce32d911a86c2286ccb90b8ffbe1ca23b8d004` | Git at `5150382a47ff` |
| `DLI_FINAL_COMPARISON.md` | `native/dli/experiments/verified_temporal300k_hnsw.json` | `fa0a72b4c59442732f0ee611c14759b8462aa7e2a343dce403d6a4691fe0856f` | Git at `5150382a47ff` |
| `DLI_FINAL_COMPARISON.md` | `native/dli/experiments/verified_temporal300k_lmi.json` | `e1a695712744709794f2046e8a634416c76dd56a3d282f09226f3f74c12d7098` | Git at `5150382a47ff` |
| `DLI_FINAL_COMPARISON.md` | `native/dli/experiments/verified_temporal300k_e1.json` | `953a0a34beec863ba00f217eb73915821bd2e93bc6263f031c1e5c522349c1f4` | Git at `5150382a47ff` |
| `DLI_FINAL_COMPARISON.md` | `native/dli/experiments/verified_temporal300k_e1r.json` | `ae50eebd2d95dada0d1b4d4acc128e2d48299a04d496e8a5b81eecdcba9bb644` | Git at `5150382a47ff` |
| `dli_10m/DLI_10M_RESULTS.md` | `native/dli/experiments/verified_dli_full10m.json` | `f710ec46f333dfbbe212740229ce0bccab8803bd5bdaeab9649b59d0b98de2a0` | Git at `5150382a47ff` |
| `DLI_10M_QUALITY_RESULTS.md` | `native/dli/experiments/verified_temporal_quality10m.json` | `fe0d2621f25a00fcfe6ece09170b0739bea3d5c8d500d55145256ba618123850` | Git at `5150382a47ff` |
| `DLI_10M_QUALITY_RESULTS.md` | `docs/research/PG_SPACE_MAINTENANCE.json` | `a85722a093bcc1974e34a155166806485d9957189fc0b5beea3880dd79eeaeeb` | Git at `5150382a47ff` |
| `DLI_10M_QUALITY_RESULTS.md` | `docs/research/DLI_E1_PAGE_FOOTPRINT.json` | `28145848d2dabcadff3b568bdeabc3d61c0385a20b952555ae01c506a203915b` | Git at `5150382a47ff` |
| `architecture/DLI_POSTING_RECLAMATION.md` | `native/dli/experiments/verified_posting_reclamation.json` | `94c11dde2fb8410b3eea2e73e53dda5e16525e8a607f1ed9f1d318823959dfec` | Git at `5150382a47ff` |
| `architecture/DLI_POSTING_RECLAMATION.md` | `native/dli/experiments/verified_temporal_full10m_reclamation.json` | `7db27a1448e51004ee6d7fa279ee3e10d2eb532fdea0c05dbdf01afb11ebe831` | Git at `5150382a47ff` |
| `r3_replication/R3_PILOT_RESULTS.md` | `native/dli/experiments/verified_r3_pilot.json` | `939f50a05301851d5cb7f27dee1e45b0f11816abb68d229c9ebd11d881c32cb9` | Git at `5150382a47ff` |
| `r3_replication/R3_FIRST_WINDOW_RESULTS.md` | `INSERT_ONLY_WINDOW_00_ANALYSIS.json` | `1e33672e6b9764e55168e1906725086f04a201c22a54fb111d7fbd112347c100` | Retained analysis, digest recorded in the source report |
| `R3_INSERT_ONLY_RESULTS.md` | `INSERT_ONLY_PRIMARY_ANALYSIS.json` | `8b061aefa6ffd96f0a7abcb14a3694890c416391ede701d2d5536e6fbd4cd413` | Retained analysis, digest recorded in the source report |
| `R3_SHIFT_MQ_RESULTS.md` | `SHIFT_MQ_PRIMARY_ANALYSIS.json` | `39f2a8eb299f51a76f7751247e10d04bbf6daa460eae06d5b18c59fa07dea2c9` | Retained analysis, digest recorded in the source report |
| `r3_replication/R3_SHIFT_IDS_OOD_RESULTS.md` | `docs/research/R3_SHIFT_IDS_ANALYSIS.json` | `52bde73660d6d0172cbc6d7414aeb548a45266130e77c96eb39a254d56c940f4` | Git at `5150382a47ff` |
| `r3_replication/R3_SHIFT_IDS_OOD_RESULTS.md` | `docs/research/R3_SHIFT_OOD_ANALYSIS.json` | `18520869df6515369972e5351418d23d65831308eb27c1c296db9b872f211651` | Git at `5150382a47ff` |
| `DLI_IMBALANCE_TRIGGER_RESULTS.md` | `TRIGGER_PRIMARY_ANALYSIS.json` | `ff5d76e9e22b84570d92a08236ebfd8270064eae8b099dbca34c788b840694d1` | Retained analysis, digest recorded in the source report |
| `DLI_BEST_NATIVE_PILOT_RESULTS.md` | `docs/research/DLI_BEST_NATIVE_PILOT_ANALYSIS.json` | `3e49443296f90c5be3020e42d288b471ba450bf8b2894137c72aa4b4b040f81d` | Git at `5150382a47ff` |
| `DLI_SUSTAINED_MAINTENANCE_RESULTS.md` | `FIVE_PAIR_ANALYSIS.json` | `cb432d132aded46cb0c48b93bcec2f72bb2bfefc3c3b29a5ca481ae1dec5d943` | Retained analysis, digest recorded in the source report |
| `dli_10m/DLI_10M_SAME_NODE_PROJECTION_1M.md` | `native/dli/experiments/dli_10m_same_node_projection_1m.json` | `d8303556b82dc592131ffd097b33cac8a029b6e9c3c48e3eae19a7a4fff4194f` | Git at `5150382a47ff` |
| `cli/CLI_PG_WALLTIME_AUDIT_2026-11-30.md` | `docs/research/CLI_PG_REPLICATION_MANIFEST.json` | `75fbcb8ea729b0437c44dd4b61abf7bfb9167b45a103a3015acec86ef211628f` | Git at `03c21f36d0b0` |
| `cli/CLI_PG_W3_CONTINUATION_2026-11-30.md` | `docs/research/CLI_PG_W3_EXECUTION_WINDOWS.json` | `0d5bcd491ab6e6477f8a0d3509680f25a40251a5817377ba7b52ed6a2e7ee7f9` | Git at `03c21f36d0b0` |
| `cli/CLI_PG_W3_CONTINUATION_2026-11-30.md` | `docs/research/CLI_PG_W3_OBSERVED_TIMING.json` | `c34a89db54d69ec84dc5445a645a944abb88f4ffb6ae3fac0742807d94908f1a` | Git at `03c21f36d0b0` |
| `architecture/DLI_SCALING_OPTIMIZATION.md` | `native/dli/experiments/verified_temporal_level4.json` | `d3ccf30368c94fec981713efec5be644f53ba51df3b34f8f07d43aad1b50312e` | Git at `5150382` |
| `architecture/DLI_SCALING_OPTIMIZATION.md` | `native/dli/experiments/verified_temporal_scaling.json` | `e7050fd1a25d510fbdb03258f0f3638971027467c851135c29fd43ef4a59f258` | Git at `5150382` |
| `cli/CLI_PG_W3_CALIBRATION.md` | `docs/research/CLI_PG_W3_WALLTIME_EVIDENCE.json` | `cc34f32afa8e92510094b58605dc125dc8709ce57bfe1d7fbd8f4e8bc9e4178e` | Git at `03c21f3` |
| `cli/CLI_PG_W3_CALIBRATION.md` | `docs/research/CLI_PG_SLOW_HOST_PROJECTION.json` | `2c0032d10c639075d7902e5f8ad3459dd3488fbf9bf65159e9a243e6304c04b3` | Git at `03c21f3` |
| `cli/CLI_PG_REPLICATION_READINESS.md` | `docs/research/CLI_PG_WINDOW_FIXTURE_EVIDENCE.json` | `ceceb1c0cd6d64a47075cfdadf3a0ac0db9a7fb114986b7eaea03c765d21f737` | Git at `03c21f3` |
| `cli/CLI_PG_REPLICATION_READINESS.md` | `docs/research/CLI_PG_REPLICATION_OPTIONS.json` | `9545019e088b07939abec2b819e4bda1eefda2dc897da48826592ff962bbfd33` | Git at `03c21f3` |
| `cli/CLI_PG_REPLICATION_RESULTS.md` | `CLI_PG_PRIMARY_ADMISSION.json` | `89933575726c27162d26ac204f3d486b030d4d673a8dd967336ee65994cf46a8` | Git at `84f5f32b204e`; MetaCentrum `postgresql-cli-replication-20261129/analysis-20261201.GxI9rCco/CLI_PG_PRIMARY_ADMISSION.json` |
| `cli/CLI_PG_REPLICATION_RESULTS.md` | `CLI_PG_W3_BOUNDARY_ANALYSIS.json` | `d387d8bfc60f741abb456fe6c74a4274d778baa2b1f927fa9bfaad373e0a0829` | Git at `84f5f32b204e`; MetaCentrum `postgresql-cli-replication-20261129/analysis-20261201.GxI9rCco/CLI_PG_W3_BOUNDARY_ANALYSIS.json` |
| `cli/CLI_PG_REPLICATION_RESULTS.md` | `CLI_PG_PRIMARY_ANALYSIS.json` | `d082cf37cf958060187fbf158bf8c8d16a07b49be9cdc362915abdd8b7543edd` | Git at `84f5f32b204e`; MetaCentrum `postgresql-cli-replication-20261129/analysis-20261201.GxI9rCco/CLI_PG_PRIMARY_ANALYSIS.json` |

## MetaCentrum archive manifests

| PBS job | Manifest path relative to research root | Manifest SHA-256 |
|---|---|---|
| 25749156 | `postgresql-native-lmi-20261119/runs/25749156.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `f9a494737e18de8230d84ade224c9a60a3e320ce0c3960da733001f236b86a8a` |
| 25751324 | `postgresql-native-lmi-20261119/runs/25751324.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `0267e4084d2a0866919ce3ff86a99ab89417a2f837ead20ed78e398171dae16e` |
| 25794264 | `postgresql-native-dli-20261120/runs/25794264.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `985d2f117c8a163e3f412aa985407c62d329455adb369d107879efc164dc4c34` |
| 25840511 | `postgresql-native-temporal-dli-20261121/runs/25840511.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `5048ba24e22536d7b0d4279826af8cf62d81c9edb0b0204d2c8350847115042c` |
| 25859979 | `postgresql-native-temporal-dli-20261121/runs/25859979.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `f4bed3ea49592579b9adff93815f8722423e699d7fe021e26cd59f4bb09bf603` |
| 25888794 | `postgresql-native-temporal-dli-20261121/runs/25888794.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `87b027a6d9faa5fa25334fc25a2e5452f023502f5bdfce1aaa15e4575220a4ff` |
| 25888796 | `postgresql-native-temporal-dli-20261121/runs/25888796.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `933c2c9da599c4178d896bb3f6157cf622274adf3aa8a96e0cb7d1e0bec5f6ea` |
| 25888797 | `postgresql-native-temporal-dli-20261121/runs/25888797.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `f56593976fa1b546b2d8bb93b3374f535d8b88e3a78efad972846b1a98549232` |
| 25889133 | `postgresql-native-temporal-dli-20261121/runs/25889133.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `f5cb7cc29c81e069ecbd20ee88e60cf9ce4d896e5c1678d62b6b804dc5979b5e` |
| 25889136 | `postgresql-native-temporal-dli-20261121/runs/25889136.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `03cd5cb38375aaa4204024852d075bb22d72e76b83492a0c1110cc4d3b515602` |
| 25889138 | `postgresql-native-temporal-dli-20261121/runs/25889138.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `7ecfd7453d02d1b757f05c540469c48bd00cb766567c7f0b6dafb7f68243fd0c` |
| 25893679 | `postgresql-native-temporal-dli-20261121/runs/25893679.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `f5bc9c1376d0c8500bd806a604b316dfb8bccb582cb6a7d3e328b458c80cc6a3` |
| 25893680 | `postgresql-native-temporal-dli-20261121/runs/25893680.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `da97e9f44e2d7a65869589938c0cfdaa6c4dd76662419b812363955d8cdef0e8` |
| 25910367 | `postgresql-native-temporal-dli-20261121/runs/25910367.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `396bd4bd2a761b9bab2057efe74794e6ca5ad563a702c40bb85e5d7e64e43d84` |
| 25940231 | `postgresql-native-temporal-dli-20261121/runs/25940231.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `e6067559954329e78c4e41f47865698a45a9bf5d47ad0b102ac176e04f703d50` |
| 25940232 | `postgresql-native-temporal-dli-20261121/runs/25940232.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `086805d3c4f9acaafb11fd8fa6ccc3eb95dc308435f9a2c033bb5a0b81f19adc` |
| 25940234 | `postgresql-native-temporal-dli-20261121/runs/25940234.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `e75ae4c6c4fb050e900cd0ee626d38ef4e6b4616d57508115633e5789b43f3ae` |
| 25998622 | `postgresql-native-temporal-dli-20261121/runs/25998622.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `86b1a8f5b248ace3fae50231181c8d4cf1bc743c7db786ee3a4833e35683c91f` |
| 26000095 | `postgresql-native-temporal-dli-20261121/runs/26000095.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `4fb0872bd6c96d967beb47cc97e8ae7c5f849d501c00dec49a0f78171b1ed4c2` |
| 26000119 | `postgresql-native-temporal-dli-20261121/runs/26000119.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `09af8f293c5811c008ff9f466bbe7a905acf1d1b8303ee4de661fdd5665f442c` |
| 26001647 | `postgresql-native-temporal-dli-20261121/runs/26001647.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `5b4b8d5ca9369f14295201be003bfd91bdd99988862d10401eb467fb9a049576` |
| 26041853 | `postgresql-native-temporal-dli-20261121/runs/26041853.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `cc9441cfc3d470d41941fd81d243de8cf05aa271063110e340d9f78324eac9fc` |
| 26041859 | `postgresql-native-temporal-dli-20261121/runs/26041859.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `d384f96f94056b163c485b1730ef029715540ba371d41b7777823513cd1a7b86` |
| 26041860 | `postgresql-native-temporal-dli-20261121/runs/26041860.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `ac18421e1c3172df0f4536af2bd0ac6e0943dbd94bd7bba2325372e796f051cb` |
| 26041867 | `postgresql-native-temporal-dli-20261121/runs/26041867.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `ed2ee721b6504b39d7e846ddea42e43af3a1bf607990e74d29468a4e959314a5` |
| 26041873 | `postgresql-native-temporal-dli-20261121/runs/26041873.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `0db0b727ea38ab9c5ecda281a2e20b0cdec4cf57e72ee69028a5d2130074b936` |
| 26041878 | `postgresql-native-temporal-dli-20261121/runs/26041878.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `aca24356be9af0325bcda1d03514bd7605c5c820c13c85bc7da7564404655a5b` |
| 26041881 | `postgresql-native-temporal-dli-20261121/runs/26041881.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `0ea92b5c863a1a06ec9a7931d4434ca722cd7f90597878a5da4f1cc5ec89d297` |
| 26041906 | `postgresql-native-temporal-dli-20261121/runs/26041906.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `6c3612d75fff8154d540e6510a870c0d7112483e7bd815a9a42a33efbc520366` |
| 26074419 | `postgresql-native-temporal-dli-20261121/runs/26074419.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `2a8437680b10e3c4339ae4f9710d83faafae9b676c4659a5d088bb457cff001f` |
| 26074463 | `postgresql-native-temporal-dli-20261121/runs/26074463.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `11f83b1b74bbcbcaca0fafc14ca61cd7f17efeb9bd235fd4024250559077594b` |
| 26074464 | `postgresql-native-temporal-dli-20261121/runs/26074464.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `9175c4a1a5b36e36ddd04efd6adcb6bdf880d226ede9095ad617f32b84de2678` |
| 26074465 | `postgresql-native-temporal-dli-20261121/runs/26074465.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `429ea430f8bb6638836c3e2729bb5ed5e30068af3b94568d90697fb922504324` |
| 26074467 | `postgresql-native-temporal-dli-20261121/runs/26074467.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `133e82efe114e167eb6413707fd95f138550630a137e4ed382c8c89dfaa7f966` |
| 26074468 | `postgresql-native-temporal-dli-20261121/runs/26074468.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `0f509d32ba864e0f839a7739ca75dc7a8b7803495af8798cb1f5bc832963acf3` |
| 26074469 | `postgresql-native-temporal-dli-20261121/runs/26074469.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `e9adbda9e60194041d40be0a59a6e8afe46188008e65fb338f60692afdc12b45` |
| 26074473 | `postgresql-native-temporal-dli-20261121/runs/26074473.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `fcc7b2f0f79d5af9af585c549fb6c43ccaadf2ca14b74595cf9c95bc11b671b5` |
| 26074818 | `postgresql-native-temporal-dli-20261121/runs/26074818.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `090c23a516b9e7bbd1da72fa65ffadc43b0533a3e6f9796b031af4cf5c52b99e` |
| 26074822 | `postgresql-native-temporal-dli-20261121/runs/26074822.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `6a5d6e67dd3c6ee84ac309349d974104df4edf150c30095bfaf5d14d236b0b22` |
| 26074823 | `postgresql-native-temporal-dli-20261121/runs/26074823.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `d80c7885d6eedb653c26cd270f3559438a6e86c9eb4a73f4ac5dad734ad4884f` |
| 26074824 | `postgresql-native-temporal-dli-20261121/runs/26074824.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `8b46c5ef77ac82bbda070341ffe3e763065cfc27afb88f599a4b99463edeaa32` |
| 26074838 | `postgresql-native-temporal-dli-20261121/runs/26074838.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `b8db07c929b57ec50fe06fba43c48b5a9e8fd749a729dd7817f9b4848b8b3182` |
| 26076991 | `postgresql-native-temporal-dli-20261121/runs/26076991.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `a1d4b7a67402e0f9f0b6e44d22a77e9331099855ff75acb31b5cf9880b85512a` |
| 26076996 | `postgresql-native-temporal-dli-20261121/runs/26076996.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `9a5de0fe149e35b9b26d27a23ecde389f1814c521e6607c4f04eefada210a555` |
| 26077003 | `postgresql-native-temporal-dli-20261121/runs/26077003.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `ac08f693dba4355d26b909292304f6029d01a78dea18e5008de537060256de2a` |
| 26077006 | `postgresql-native-temporal-dli-20261121/runs/26077006.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `724e0b3f288d852a7b196d7cac902193649cb117c6b503846835c9d8f592c4d4` |
| 26077008 | `postgresql-native-temporal-dli-20261121/runs/26077008.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `ca1c2f494c172a937c75f00c48187e4eb56ab6ea8134fb852a1c4d257f699de7` |
| 26077010 | `postgresql-native-temporal-dli-20261121/runs/26077010.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `bff27b46e9fed50581ab4a1858f2ee5cc885b18d00804364a3517be1e801395d` |
| 26077108 | `postgresql-native-temporal-dli-20261121/runs/26077108.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `c6f5433984acd4651bc2d26f2e1b2489c78470aef83eac761f8132018fff3205` |
| 26131252 | `postgresql-cli-replication-20261129/runs/26131252.pbs-m1.metacentrum.cz/SHA256SUMS` | `c12d9fea248458f23aa32f71c0e6acb903920981ac2070f6c11ea3b4928c28f4` |
| 26131253 | `postgresql-cli-replication-20261129/runs/26131253.pbs-m1.metacentrum.cz/SHA256SUMS` | `56affec7607e1e0204a07310de6070f007b1af136c66250df08c01144e42638e` |
| 26131254 | `postgresql-cli-replication-20261129/runs/26131254.pbs-m1.metacentrum.cz/SHA256SUMS` | `47a1f5ac2edfabb3a00f814dee206ca01a475141291856d4485517b8d407f87b` |
| 26131255 | `postgresql-cli-replication-20261129/runs/26131255.pbs-m1.metacentrum.cz/SHA256SUMS` | `2f81ab8fee4f4cd45ac6d7744e5cc5da489bd4c7a5af4edf0877970138a52c47` |
| 26131258 | `postgresql-cli-replication-20261129/runs/26131258.pbs-m1.metacentrum.cz/SHA256SUMS` | `9d09d50cec92b5ef78b4166342be9aa043d8f986c062917846e8dcf199baac7a` |
| 26131259 | `postgresql-cli-replication-20261129/runs/26131259.pbs-m1.metacentrum.cz/SHA256SUMS` | `ab876b730044508492cd06141e62447b1d43f600f3bf7d76a82c7fbe8fcef333` |
| 26131260 | `postgresql-cli-replication-20261129/runs/26131260.pbs-m1.metacentrum.cz/SHA256SUMS` | `39b02451295ca64d25a2b49b572b74b9f9d8d60bbfa9934bc6806294d19aa14c` |
| 26131261 | `postgresql-cli-replication-20261129/runs/26131261.pbs-m1.metacentrum.cz/SHA256SUMS` | `186c1a191f3e7d970f43373705347227c9c4fdcd4eb7eb344071d72068ce3f5a` |
| 26132133 | `postgresql-cli-replication-20261129/runs/26132133.pbs-m1.metacentrum.cz/SHA256SUMS` | `9b86a7c80b1b5474fa6b763e308881311618ef672cbc0a40c2b878d3d343d65f` |
| 26132134 | `postgresql-cli-replication-20261129/runs/26132134.pbs-m1.metacentrum.cz/SHA256SUMS` | `ae58b34d8d62a434f0bd36b402eb40faa5242e78eb64a6caa2ff7fdcd4edfe6d` |
| 26132135 | `postgresql-cli-replication-20261129/runs/26132135.pbs-m1.metacentrum.cz/SHA256SUMS` | `2430fee02b458094a982ae6d510dfbd16c486e7020e941e97fa13e528a031c35` |
| 26159684 | `postgresql-cli-replication-20261129/runs/26159684.pbs-m1.metacentrum.cz/SHA256SUMS` | `2fbf1473243c543b6bc07b1fc0e5c8c6371af278f70cff535e3983b454bc6cf0` |
| 26159685 | `postgresql-cli-replication-20261129/runs/26159685.pbs-m1.metacentrum.cz/SHA256SUMS` | `6f232b5098048d40a2467e9d90c7f71dd055e9c5415eca2aec1b712ba8305bc1` |
| 26159686 | `postgresql-cli-replication-20261129/runs/26159686.pbs-m1.metacentrum.cz/SHA256SUMS` | `67c66c07a25929622133248f562428a3808077ec11e8090ba24e092aa6daa7ba` |
| 26159687 | `postgresql-cli-replication-20261129/runs/26159687.pbs-m1.metacentrum.cz/SHA256SUMS` | `be3cc1a04de59c9c8dd6e8946f9662beb4c609112ae15fc9276581308d237527` |
| 26159688 | `postgresql-cli-replication-20261129/runs/26159688.pbs-m1.metacentrum.cz/SHA256SUMS` | `0cb4c8324ab1a8d7378b095fc9c480d2ee51f6f8ee7e9e7d400cb88485f2b67b` |
| 26159689 | `postgresql-cli-replication-20261129/runs/26159689.pbs-m1.metacentrum.cz/SHA256SUMS` | `44e327d438cab06c8a8a82a8ab2f4e80115b59a60761c4b37441797a6f48b60f` |
| 26159690 | `postgresql-cli-replication-20261129/runs/26159690.pbs-m1.metacentrum.cz/SHA256SUMS` | `36b27a4aca6b655a24582fd856bef41c02633095fd1e2ae712bf1b9e316ca10a` |
| 26159691 | `postgresql-cli-replication-20261129/runs/26159691.pbs-m1.metacentrum.cz/SHA256SUMS` | `7072b329b839faffffdf7a81b2c2899f3427c19c6a3a434dbe67769ce2dc1704` |
| 26175253 | `postgresql-cli-replication-20261129/runs/26175253.pbs-m1.metacentrum.cz/SHA256SUMS` | `72f7decad8f753a0de06f849475e6d30fe2e6674fd860772ae99eea09602a64c` |
| 26175254 | `postgresql-cli-replication-20261129/runs/26175254.pbs-m1.metacentrum.cz/SHA256SUMS` | `bff5b06659f0abd3cc343a5ebd7a1e47844c1887685a8e7eaeef3e53f79da87c` |
| 26175255 | `postgresql-cli-replication-20261129/runs/26175255.pbs-m1.metacentrum.cz/SHA256SUMS` | `c05b2df132cf169b12f82346f48bcdb06ab6ffef771c270e82fc1ad7ca09a22b` |
| 26175256 | `postgresql-cli-replication-20261129/runs/26175256.pbs-m1.metacentrum.cz/SHA256SUMS` | `c9b54f9061e54f6ce5b10b41d4643e5d968e7d22f4b8b6a9ac063a1233a38e66` |
| 26175258 | `postgresql-cli-replication-20261129/runs/26175258.pbs-m1.metacentrum.cz/SHA256SUMS` | `e4b4359f4909ac0c1c329c0b5c4e1c933655fdfa4ec50ad1ede98c24e7df3910` |
| 25820777 | `postgresql-native-temporal-dli-20261121/runs/25820777.pbs-m1.metacentrum.cz/DRIVER.SHA256` | `d06feaa308cbe95ba0e7d3252c1e148eb79f7aaf10eb442c203c48d0fb76c1f5` |
| 25820777 | `postgresql-native-temporal-dli-20261121/runs/25820777.pbs-m1.metacentrum.cz/ARTIFACTS.SHA256` | `36048827036cfe1885f2177db5dedd2699bfa53f6cde514e20f9a2852dbaf3f6` |
| 26087302 | `postgresql-cli-calibration-20261128/runs/26087302.pbs-m1.metacentrum.cz/SHA256SUMS` | `6d748a780ae0d68d88dcfe8e1a7e4def12969eaf9b0563b226444c7b51ff8f3c` |
| 25828450 | `postgresql-native-temporal-dli-20261121/runs/25828450.pbs-m1.metacentrum.cz/DRIVER.SHA256` | `0d36b1321d82e375c262584aa2400a1b1ef0dd6f3d1b3b588a5e0166af518d0d` |

## Freeze blockers and exclusions

- Failed attempts indexed for provenance only: 25888794 25888796 25888797 25889133 25889136 26000119 26074468 26074838 26131254 26131255 26131258.
- All CLI W3 archives passed. The PostgreSQL W1–W3 paired analysis and
  descriptive boundary audit are indexed below.
- The descriptive CLI join under the frozen addendum is complete at
  `9c2e2eb2236c2377055ba19c12b16a55d63a0925`. PostgreSQL A9 runs
  are outside scope. Qdrant W3 IVF seed 20261205 remains **failed
  gate (walltime), descriptive only**.
- Failed reclamation job 25828450 retains a driver checksum manifest only.
- Local-only SQL and filtering fixtures have no MetaCentrum manifest.
  Retained, untracked analysis locations and unresolvable manifests remain provenance gaps.
- R3 Constant-R primary, Trigger V2, Q10, Q11 and the 10.12M same-node comparison
  have no admitted primary result in the current record.
- Use [cross-engine synthesis](CROSS_ENGINE_SYNTHESIS.md) as an interpretation index.
  Source reports and their derived artifacts remain the evidence of record.

## CLI recovery and next analysis checkpoint

- [Lifecycle review](cli/CLI_PG_LIFECYCLE_REVIEW.md) covers the W2 repair
  and native publication on the replica fixture. The three original W2
  failures remain excluded. All W2 replacement windows were accepted.
- The 30 November 22:35 CET `pbs_rstat -f` check found no planned
  reboot overlapping the assigned W3 requests. The hosts were
  `luna203` for 26175253 and 26175254, `fobos16` for 26175255 and
  26175256, and `fobos18` for 26175258. All five were running at the
  22:39 CET check. Refresh reservations and verify the actual placement
  and end states on completion.
- The registered PostgreSQL analysis and descriptive boundary comparison
  are complete at `84f5f32b204effad372bc42a692cb0cbd61b88fd`. All 21 assigned windows passed.
  Results and archive links are in the table above. The
  separate [cross-engine CLI comparison](cli/CLI_PG_CROSS_ENGINE_COMPARISON.md)
  uses Qdrant A8 commit `b16249a43`, the shared seed-20261201 panels,
  and the frozen descriptive rules.
- [Temporal DLI metric scope](architecture/DLI_METRIC_SCOPE.md) places L2 and IP
  outside the proposed freeze and records the existing pgvector
  controls for both metrics.

## Same-plan correction and metric limitation

The shared W1 labels give a re-run on the same plan (run-to-run
stability). W2 and W3 peer plans have distinct live-set histories.
PostgreSQL Option A executes seed 20261201 alone, with repeated
full-prefix W3 windows providing one plan. The
[frozen cross-engine addendum](cli/CLI_PG_CROSS_ENGINE_ADDENDUM.md)
pins the input audit, eligible arms and descriptive estimands.

Temporal DLI is cosine-only in the 20 December results freeze.
Qdrant's research-only Euclidean and inner-product LMI build is
outside the PostgreSQL result scope. [Metric design note](architecture/DLI_METRIC_SCOPE.md)

## Completed CLI comparison evidence

[cli/CLI_PG_CROSS_ENGINE_COMPARISON.md](cli/CLI_PG_CROSS_ENGINE_COMPARISON.md)
at `9c2e2eb2236c2377055ba19c12b16a55d63a0925` contains nine
matched variant cells and 15 Qdrant E1 cells. PostgreSQL's E1
cells are unavailable. The verified archive locations and manifest
hashes for the 18 Qdrant jobs are retained in the fixed-work receipt.
The peer analysis ran in place. Raw files remain on MetaCentrum.

| Derived JSON | SHA-256 |
|---|---|
| `CLI_PG_CROSS_ENGINE_FIXED_WORK.json` | `33935fa3d314989cd13d7cd86c9fe0658b073f9ea2822652bcd6c06f9000a5bd` |
| `CLI_PG_CROSS_ENGINE_WORK_JOIN.json` | `f909414b6a5b7601c1c4476b2d584a1cec1d53bcf49acac0352efc3325149a27` |
