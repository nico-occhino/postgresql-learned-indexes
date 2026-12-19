# Evidence index (PostgreSQL): what the thesis may claim, and where the evidence is

**As of 14 December 2026.** One line per claim: the claim in short, the document that reports it, the protocol it was
run under, and how it was verified. Numbers are copied from the cited documents, which govern. This file mirrors
Qdrant's `research/EVIDENCE_INDEX.md` so that the thesis has one map per engine; it adds no result. Paths are relative
to `docs/research/`.

**Verification levels** (as Qdrant's index)
- **2A:** preregistered, analysis agreed by two independent analyzers (1e-9 relative, identical decisions).
- **P:** preregistered, single analysis (with an independent validator or checker where stated).
- **D:** descriptive (no preregistered estimand), with its verification stated in the document.
- **E:** engineering pass/fail test with a written protocol.
- **H:** historical exploration (narrative only).

## 1. Integration (supervisor Task 4.1)

| Claim | Evidence | Protocol | Level |
|---|---|---|---|
| Static LMI (`lmi`), temporal DLI (`dli`) and the collection-level CLI are native PostgreSQL index access methods: WAL-logged, MVCC-visible, VACUUM-aware, with transactional publication | `native/lmi/README.md`, `native/dli/README.md`, `native/cli/README.md`; [architecture map](architecture/ARCHITECTURE_MAP.md); [correctness gate](architecture/POSTGRESQL_CORRECTNESS_GATE_2026-11.md) | `native/lmi/tests/run_wsl.sh --learned` (40 PASS on 7 Dec, [STATUS](STATUS.md)) and the suites listed there | E |
| Crash and WAL-replay behaviour: committed buffers replayed, interrupted inserts and publications invisible, the prior generation queryable after interrupted REINDEX or publication | the native suite above; [DLI architecture](architecture/DLI_ARCHITECTURE.md) | the same suites | E |
| A trained DLI-best publication survives an immediate stop (generation 2, exact top-30 after restart), on a disposable 6,000-vector fixture | [trained publication gate](task43/fpg/TASK43_TRAINED_PUBLICATION_GATE_2026-12-06.md) | that gate | E (local fixture only) |
| Routers are importable across engines: exported LMI1 payloads, live IDs and publication hashes checked (Q4) | [router export](shared_questions/Q4_ROUTER_EXPORT.md) | Q4 | E |
| **Planner:** on the research branch (the Task 4.3 build) DLI has no temporal cost estimator; experiments force and audit the named plan. A cost estimator chosen unforced at bounded budgets exists only on `engineering/dli-planner-20261124` (not merged) | [STATUS](STATUS.md) current state; `native/dli/README.md` | — | E (branch-scoped) |
| **Space leak, fixed at 10M on the engineering branch:** without the fix, 2,039,405 unreachable pages at 10M (40% of the index); with it (drained buffers, anchors and metadata reused), **0**, the 1,002 protected build pages remaining, index 40.2 → 25.7 GB. The Task 4.3 runs did not switch it on (corrected in §7). This check was insert-only | [audit](architecture/AUDIT_2026-11-22.md) §2; [re-measurement and result](architecture/DLI_PAGE_LEAK_REMEASUREMENT_PROPOSAL_2026-12-07.md) | audit census; job 26407830 | E (pass; memory peak 93.4 of 96 GiB) |
| **Not claimable:** sustained concurrent service on the research build, posting/directory corruption and mixed-generation fault injection, long-running writer contention, search during maintenance (`native/dli/README.md`), native distributed MVCC | — | — | — |

## 2. Static learned index (November)

| Claim | Evidence | Protocol | Level |
|---|---|---|---|
| The full 10.12M PostgreSQL static LMI run is complete with exact SQL ground truth over all stored vectors, independent Float64 rescoring and named-plan checks; static studies are frozen, not rerun | [gap decision](static/STATIC_EXPERIMENT_GAP_DECISION.md) | that decision | P/H |
| Router identity with the accepted Qdrant generation is bit-exact; the paired Qdrant query archive comes from a different training | [comparability audit](static/STATIC_CROSS_ENGINE_COMPARABILITY.md); [audit](architecture/AUDIT_2026-11-22.md) §5 | audit | D |
| Single-level DLI at 10.12M: build, append and drain completed (job 25794264) | [10.12M single level](dli_10m/DLI_10M_RESULTS.md) | [10M protocol](dli_10m/DYNAMIC_EXPERIMENT_PROTOCOL.md) | D |

## 3. The dynamic learned index: replication of Qdrant's Phase 3 (R3) and related studies

| Claim | Evidence | Protocol | Level |
|---|---|---|---|
| The multi-level penalty reproduces at 10.12M: PostgreSQL E1 needs 2.35× [1.88, 3.19] the work of the static LMI (Qdrant 2.40) | [10.12M quality](DLI_10M_QUALITY_RESULTS.md) | [temporal quality preregistration](PREREGISTRATION_TEMPORAL_QUALITY.md) | P |
| Insert-only: E1 passes the ±2 pp cross-engine equivalence test at all 21 snapshots; on the same node HNSW reaches 0.90 with lower warm latency than E1 | [Insert-only](R3_INSERT_ONLY_RESULTS.md) | [R3 preregistration](r3_replication/PREREGISTRATION_R3_REPLICATION.md) | P (independent validation) |
| Retraining under drift (Shift MQ): +10.31 pp [10.05, 10.57] at 50K, R3a supported (Qdrant +11.44 pp) | [Shift MQ](R3_SHIFT_MQ_RESULTS.md) | R3 | P |
| Shift IDS/OOD: retraining gains +7.36 and +7.15 pp at 50K | [IDS/OOD](r3_replication/R3_SHIFT_IDS_OOD_RESULTS.md) | R3 | D (validator rerun matched byte for byte) |
| Constant-R, E1: recall −0.000765 [−0.001305, −0.000224] against Qdrant, work +7.43 [−6.24, +21.09]; not an equivalence verdict | [Constant-R](r3_replication/R3_CONSTANT_R_RESULTS.md) | R3 | D (independent checker) |
| Snapshot parity: under matched topology the batch-11 gap narrows from 22.50 to 0.21 pp | [topology replay](r3_replication/DLI_SHIFT_TOPOLOGY_REPLAY.md) | Q4 | D |
| The imbalance trigger recovers 39.4% of the E1R gain with 12.1% of its trainer time; the 50% criterion is unmet | [trigger results](DLI_IMBALANCE_TRIGGER_RESULTS.md) | [trigger preregistration](trigger/PREREGISTRATION_DLI_IMBALANCE_TRIGGER.md) | P (negative) |
| DLI-best against E1 on validation pilots: work ratio 0.9014 (Insert-only), 0.8815 / 0.7788 / 0.7066 (Shift MQ / IDS / OOD) | [DLI-best pilot](DLI_BEST_NATIVE_PILOT_RESULTS.md) | pilot gates | D (validation only) |
| Maintenance under load: the unlocked worker has higher writer p99 in all five pairs (planner branch) | five-pair results at `578cf16` (cited in [synthesis](CROSS_ENGINE_SYNTHESIS.md) Q6) | its preregistration | P (branch-scoped) |
| Filtering on the shared fixture: routed R@30 at 50K 90.31–100%; exact search faster at every measured selectivity when warm | [fixture](FILTER_FIXTURE_PG_RESULTS.md); [warm latency](Q7_WARM_FILTER_LATENCY.md) | [fixture spec](shared_questions/FILTER_FIXTURE_SPEC.md) | D |

## 4. The collection-level CLI in PostgreSQL

| Claim | Evidence | Protocol | Level |
|---|---|---|---|
| CLI replication on the seed-20261201 plans: C-CLI needs 0.39–0.61× CLI's work (exploratory); CLI-I lowers work on W3 ids and mq (0.728, 0.862) | [CLI replication](cli/CLI_PG_REPLICATION_RESULTS.md) | [CLI preregistration](CLI_PG_REPLICATION_PREREGISTRATION.md) | P |
| Cross-engine CLI comparison: CLI-I lowers work in Shift MQ and IDS in both engines; Constant-R differs | [comparison](cli/CLI_PG_CROSS_ENGINE_COMPARISON.md); [addendum](cli/CLI_PG_CROSS_ENGINE_ADDENDUM.md) | frozen addendum | D |
| C-CLI replay can publish different centroids when the FAISS CPU kernel dispatch changes | [replay diagnosis](cli/CLI_PG_CCLI_REPLAY_DIAGNOSIS.md) | — | D (limit) |

## 5. Task 4.3: filters, memory, distribution (PostgreSQL)

| Claim | Evidence | Protocol | Level |
|---|---|---|---|
| **F-PG** (filtering; families F-PG-A, -B, -IVF, -CLI): DLI-best needs less work than E1 in 11/11 cells; HNSW leads on W1 wherever decidable; C-CLI 0.31–0.70× DLI-best's work in 11/11 | [F-PG results](task43/fpg/FPG_RESULTS.md) (released 11 Dec) | [Task 4.3 protocol](task43/PREREGISTRATION_TASK43_DRAFT.md), training-realisation note and addendum | 2A (91 comparisons) |
| **M-PG** (memory budgets): answers unchanged under every cap; p50 at ¼ F ×1.85 (DLI-best) … ×16.7 (CLI) | [M-PG results](task43/mpg/MPG_RESULTS.md) (released 9 Dec); [B](task43/mpg/MPG_MEMORY_BASE_B_1M_2026-12-08.md) | Task 4.3 protocol | 2A (859 values) |
| **D-PG** (distribution): work ×2.18 / ×2.55 for DLI-best at 2 / 4 shards (agreed); latency confirmatory from the original runs with the cross-cluster limitation; single-cluster rerun descriptive (DLI-best ×1.17 / ×1.21, 4.6–5.6× HNSW) | [D-PG results](task43/dpg/DPG_RESULTS.md) (released 9 and 11 Dec) | Task 4.3 protocol; fallback note of 11 Dec | 2A (work, latency cells); D (rerun, agreed) |
| **F-PG W2, matched cleanup** (descriptive): with VACUUM on both sides DLI-best does 1.31–1.62× IVFFlat's work; latency lower at 3 of 5 selectivities; HNSW not decidable. Corrects the reading of the released W2 control rows | [Matched cleanup](task43/fpg/FPG_MATCHED_CLEANUP_RESULTS.md) (released 15 Dec) | [limitation and option 2](task43/fpg/FPG_CONTROL_VACUUM_LIMITATION_2026-12-13.md) | 2A (14,237 values) |
| **M-PG used footprint** (descriptive): warm p50 at ¼ rises ×2.91 (E1) and ×4.04 (DLI-best) when the cap excludes unreadable pages | [Results](task43/mpg/MPG_USED_FOOTPRINT_RESULTS.md) (released 15 Dec) | [protocol](task43/mpg/MPG_USED_FOOTPRINT_2026-12-13.md) | 2A (448 values) |
| **A9-PG** other datasets | [Results](task43/A9_PG_RESULTS.md) (released 16 Dec) | [freeze](task43/primary/FREEZE_2026-12-13.md) | 2A ([17,725 values](task43/primary/A9_ANALYSIS_2026-12-16.md)) |
| **W3–W5-PG** shift and heavy deletes: DLI-best's 10% claim over E1 replicates on W3 `ids` only; 36–83× HNSW's work on W3; W4 and W5 descriptive | [Results](task43/W3_W5_PG_RESULTS.md) (released 17 Dec) | [freeze](task43/primary/FREEZE_2026-12-13.md) | 2A ([9,338 values](task43/primary/W3_W5_ANALYSIS_2026-12-16.md)) |
| **A14.3-PG** distributed CLI: work ×1.37–2.53 and latency ×0.55–0.64 on 2 and 4 servers; worse than HNSW in all eight rows | [Results](task43/A14_3_PG_RESULTS.md) (released 17 Dec) | [freeze](task43/primary/FREEZE_2026-12-13.md) | 2A ([2,338 values](task43/primary/A14_3_ANALYSIS_2026-12-17.md), after one correction in the second analyzer) |
| **Page reuse**: index 11–36% smaller, identical answers and work, latency within ±5% in all four cells | [Results](task43/PAGE_REUSE_RESULTS.md) (released 17 Dec) | `docs/research/task43/metrics/` on branch `engineering/metrics-leak-20261216` | 2A (1,138 values) |
| **AG News (Euclidean) and Llama (inner product)**, follow-up to A9-PG: the 10% claim over E1 holds on AG News W1 and W2 (0.829, 0.698) and fails on Llama (1.002, 1.000); HNSW never reaches 0.90 on Llama | [Results](task43/METRICS_PG_RESULTS.md) (released 19 Dec) | `docs/research/task43/metrics/` on branch `engineering/metrics-leak-20261216` | 2A (3,156 values); follow-up, not the original A9 |
| **A12-PG** secondary measures (descriptive) | [Results](task43/A12_PG_RESULTS.md) (released 15 Dec) | [protocol](task43/A12_PG_FREEZE_CANDIDATE.md) | 2A (14,971 values) |
| Cross-check for all three | [cross-check request](task43/TASK43_CROSS_CHECK_REQUEST.md) | two-analyzer rule | agreed (all three) |

| **A16-PG** (physical replication and restore at 1M): replicas under `wal_consistency_checking` replay batches 0–20 with 0 inconsistencies, identical answers and pages; PITR exact; a logical dump loses the learned state (CLI index not restored) | [A16-PG results](engineering/A16_PG_RESULTS.md) | [A15-PG/A16-PG protocol](architecture/A15_PG_A16_PG_PROPOSAL_2026-12-11.md) (frozen 11 Dec) | E (10/10 jobs) |
| **A15-PG** at 1M completed all arms. C-CLI never reached publication. | [Trial ledger summary](engineering/A15_PG_RESULTS.md) | [Protocol](architecture/A15_PG_A16_PG_PROPOSAL_2026-12-11.md) | E, [independent recount agreed](engineering/A15_PG_CROSS_CHECK_REQUEST.md#agreement-14-december-2026) |

## 6. Independent checks of Qdrant results (this repository as second analyzer)

| Check | Evidence | Outcome |
|---|---|---|
| A10.1 (filtering), A10.2 (memory table), A10.3 (distribution) | [A10 review](independent_checks/A10_INDEPENDENT_REVIEW_2026-12-04.md); [A10.3 readiness](independent_checks/A10_3_INDEPENDENT_READINESS_2026-12-06.md) | A10.1: all 65 R values and intervals and all 55 confirmatory decisions agree (≤ 3.7e-14); 20 Bonferroni endpoints of the descriptive correlated rows differ (family level, no decision); A10.3: agree |
| A11, A12, C1 | [A11 review](independent_checks/A11_INDEPENDENT_REVIEW_2026-12-05.md); [A12 review](independent_checks/A12_INDEPENDENT_REVIEW_2026-12-04.md); [C1/A12](independent_checks/C1_A12_INDEPENDENT_2026-12-05.md) | A11: agree. A12: the first check failed on an exact-0.90 boundary, which this side found (the C1 correction); after C1: agree |
| A14.1, A14.2, A14.4 | [A14 independent](a14_independent/README.md) | agreed (A14.2 after the author's percentile decision) |
| A14.3 | the same | agreed: 16 rows, 720 values (≤ 4.0e-14), 688 labels and every decision identical |
| A13 (100M) | [A13 independent](a13_independent/README.md) | analyzer updated 11 and 16 Dec (A13.16, known answer by a real full search), hashes committed before any output; run pending |

## 7. Not yet claimable, and stated limits
- Task 4.3 (F-PG, M-PG, D-PG): no result before two-analyzer agreement.
- PostgreSQL did not run the final-benchmark primary (shared subset deferred); its comparisons with Qdrant's primary are
  through Task 4.3 and R3 only.
- The Task 4.3 runs did not use page reuse. *Corrected 17 December:* the build does contain the page-leak fix (DLI source `75b2318`),
  but our runs never switched it on. For DLI-best with deletes that code also had a defect, found on 16 December. The planner
  cost estimator is on an unmerged engineering branch.
- HNSW builds are random in pgvector; split runs use independent builds (dated note in the Task 4.3 protocol).
- Latency is compared within PostgreSQL only; no cross-engine latency ratio.

## 14 December 2026 — sealed stages and dispatch

Paths below use `$A10` on budejovice1 and `$D = $A10/pg-primary-dispatch-20261213`.
Stage hashes cover the manifest file itself. Approval hashes are the dispatcher pins.

| File | SHA-256 |
|---|---|
| `$A10/pg-feasibility-87fce45/inputs.sha256` | `f1da6b868431066074a6682be215564bfe90023e30f47f71e297078abf3afc51` |
| `$A10/pg-static-6dddc24/inputs.sha256` | `fefaa72e89586323fcc318f23cfcebead387c516fd007808ba58fb834bb4b6ad` |
| `$A10/pg-primary-84563d1/inputs.sha256` | `8b5b61534f9133fa5711f18c2854f2b9f3c3ac405b80cf9d38312c917d07cb6d` |
| `$A10/pg-primary-fb7d604/inputs.sha256` | `afe3474a1142c6961948b812c525ffd377c40d707f8f06417071080c925207f2` |
| `$D/approval-v1.json` (superseded) | `c6b9fbe878ecdbf8ab47e132de77b150ac666cf1dfcc198221d0b7fe8bfb68ab` |
| `$D/approval-v2.json` | `c3658e7e2beda21cefa258001a468d0d8c0c56ca3d0ecf35b7b06ca550725a0e` |
| `$D/dispatch_v4.py` (superseded) | `f8c62cbb706a06ff3b6f0a5b01572e5e2abff3a606d5c5f09e6fba1af9f93dde` |
| `$D/dispatch_v5.py` (queue all eligible windows, `26e3dc7`) | `681c92710389f337a7042086372abf54a015802c9bbc16bcc9df42227149e417` |

Read `$D/{a14.3,a9,w3,w4,w5}.jsonl` alongside `$D/TASK43_FEASIBILITY_MANIFEST.md`
and the [campaign log](task43/TASK43_FEASIBILITY_MANIFEST.md). Count each PBS id once.
Output directories relative to the account home on each volume are
`lmi-metacentrum/pg-primary-20261214` and `lmi-metacentrum/mpg-used-20261213`
on plzen1 and `lmi-metacentrum/pg-feasibility-out-20261213` on brno2.

### A15-PG HNSW rerun

Both trial logs end in PASS. Both archives verified against their own SHA256SUMS.

| Archive manifest | SHA-256 |
|---|---|
| `$A10/a15pg-hnsw-insert+delete+vacuum-26494423.pbs-m1.metacentrum.cz/SHA256SUMS` | `af6f66f67308d84d9cf4654bfd693e525ad758707c6bf244d8911239f122ef14` |
| `$A10/a15pg-hnsw-publication+checkpoint-26494424.pbs-m1.metacentrum.cz/SHA256SUMS` | `6f9cc09828b0f5441b33b4d6cda3998c953d915349d1f5063759124a0cf0b22e` |

## 15 December 2026 — recovery

The [recovery record](task43/primary/RECOVERY_2026-12-15.md) specifies exclusions,
authority, replay scope and timing. [v3](task43/primary/windows-v3.json) retains
all v2 IDs except the four superseded cuts. Its source archive remains fb7d604.
The [isolated diagnostic](task43/primary/diagnostic-26515988.json) uses source
6a18227 and separate storage under plzen1 `lmi-metacentrum/pg-diagnostic-26515988`.
Both use the same sealed binaries as v2.

| File | SHA-256 |
|---|---|
| `$A10/pg-recovery-6a18227/inputs.sha256` | `1f53ee836ccc2da8e8708b6beaeb53416aac3b4301f3b0ec92ccd94dc78fe8d4` |
| `$A10/pg-diagnostic-6a18227/inputs.sha256` | `8efe396b0d2c5df4616d5a666a8fb79e0e3997e365a80cd07a61b999009c3c4e` |
| `$D/dispatch_v6.py` (diagnostic) | `8f09570e0e9c5404a17a9e3cfb3cfa2831a3f2609b969a22efa44d78992bac61` |
| `$D/diagnostic-26515988/approval-storage.json` | `e6cb0d022c3bd5b5db00cecc0228db4bc36d95406ad3c18fd83d662722a00f5a` |
| `$D/pg_recovery_20261215.py` | `4188a3c5975e4dc91b1bbe6e726ba55f19402a94c535b894f4037b880bf246b6` |
| `$D/dispatch_v7.py` (primary recovery) | `a6f095669ea3d20e1650b56e6e69ba86b4130b8b3ae514f2c4c25b0e8886f1ad` |
| `$D/approval-v3-adan.json` | `9edadc7e6adad9f4dde887197421068dc7b0d7f3cbcca5b3bd9dd8a2a635e655` |

### IVFFlat attempt 2

The [admission amendment](task43/primary/IVFFLAT_EMPTY_2026-12-15.md) was
committed as 1747905 before implementation 089e008. Only the ten authorized
replacement IDs are enabled. The [coverage report](task43/primary/IVFFLAT_EMPTY_COUNTS_2026-12-15.csv)
uses zero only for fully verified batches. Regenerate with
`python3 tools/pg_ivf_empty_report.py <windows-v3.json> <ledger-directory>`
where the verified archives are mounted. The report checks manifest and count
hashes for attempt 2. The dispatcher checks the underlying rows and trace records.

| File | SHA-256 |
|---|---|
| `$A10/pg-ivf-089e008/inputs.sha256` | `26b5b08c18fbb74219c8d5c3885f00a682729c5e723ff13ceaefbdcd7b7f3ecb` |
| `$D/dispatch_v8.py` | `271d08a2862d93a0b4742d709616018ee29c20fedb64b99776d1f1899b5f0bb3` |
| `$D/pg_ivf_empty.py` | `c0752ba284b76bf6c803ed95aaa6c7d799203aef823b560fb0ff79906ee9e901` |
| `$D/approval-v4-ivf.json` | `16df21bcaea5db1a6c452c0e6fb7ae48c36fce87ed317e695be0e42088ead87f` |
