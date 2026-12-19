# docs/research index

Where each PostgreSQL research document lives and what state it is in. Reorganised on 7 December 2026 from a flat
folder (112 moves, nothing deleted; links rewritten and checked). Status words: **current** (maintained),
**complete** (finished study or result), **frozen protocol**, **record** (dated evidence of one event),
**historical** (kept for provenance; read STATUS.md for the present state), **draft (not adopted)**.
Other folders: `a*_independent/` hold independent-analysis code with its tests; `thesis/` holds thesis
tables and drafts. Paths in prose inside documents are relative to `docs/research/`.
**Privacy note (8 December 2026):** local and cluster paths with account names were replaced by `$ROOT`, `~` or
placeholders in documents and scripts. Four hashed records keep them unchanged because editing would break their
hashes: `native/dli/experiments/verified_r3_pilot.json` and the three `metacentrum_temporal_*_submission.json`.
The JSON evidence records (and `derived/`, `recall_boundary/`, `static_*.json`) were not moved: they are
records cited by path, and only markdown documents were reorganised.

## 10–15 December 2026

- [Primary campaign](task43/primary/) — [freeze](task43/primary/FREEZE_2026-12-13.md),
  [amendment](task43/primary/AMENDMENT_2026-12-14.md), [original windows](task43/primary/windows-v1.json),
  [v2 windows](task43/primary/windows.json), [v2 chains](task43/primary/chains.tsv),
  [15 December recovery](task43/primary/RECOVERY_2026-12-15.md), [v3 windows](task43/primary/windows-v3.json),
  [IVFFlat amendment](task43/primary/IVFFLAT_EMPTY_2026-12-15.md),
  [empty replies by batch and probe](task43/primary/IVFFLAT_EMPTY_COUNTS_2026-12-15.csv) and [peer interfaces](task43/peer-interfaces/).
- W3–W5-PG — [results](task43/W3_W5_PG_RESULTS.md) (released 17 December) and [analysis record](task43/primary/W3_W5_ANALYSIS_2026-12-16.md).
- A14.3-PG — [results](task43/A14_3_PG_RESULTS.md) (released 17 December) and [analysis record](task43/primary/A14_3_ANALYSIS_2026-12-17.md).
- Page reuse — [results](task43/PAGE_REUSE_RESULTS.md) (released 17 December).
- AG News and Llama, follow-up to A9 — [results](task43/METRICS_PG_RESULTS.md) (released 19 December).
- [A9-PG](task43/a9pg/) — [results](task43/A9_PG_RESULTS.md), [protocol](task43/a9pg/PROTOCOL.md) and [input hashes](task43/a9pg/inputs-a9.sha256).
- Released 15 December, descriptive — [F-PG matched cleanup](task43/fpg/FPG_MATCHED_CLEANUP_RESULTS.md) (read before quoting
  any W2 row against HNSW or IVFFlat), [M-PG used footprint](task43/mpg/MPG_USED_FOOTPRINT_RESULTS.md),
  [A12-PG](task43/A12_PG_RESULTS.md).
- [A12-PG freeze](task43/A12_PG_FREEZE_CANDIDATE.md), [footprint supplement](task43/A12_PG_FOOTPRINT_NOTE_2026-12-13.md)
  and [agreement request](task43/A12_PG_AGREEMENT_REQUEST.md).
- Planning records — [feasibility](task43/PG_FEASIBILITY_2026-12-13.md), [capacity](task43/PG_CAPACITY_2026-12-13.md),
  [audit](task43/PG_AUDIT_2026-12-13.md) and [campaign draft](task43/PG_CAMPAIGNS_DRAFT_2026-12-13.md).
- F-PG — [W2 control limitation](task43/fpg/FPG_CONTROL_VACUUM_LIMITATION_2026-12-13.md),
  [matched cost](task43/fpg/FPG_MATCHED_COST_PROPOSAL_2026-12-13.md) and [sensitivity check](task43/fpg/SENSITIVITY_AGREEMENT_REQUEST.md).
- M-PG — [page-leak limitation](task43/mpg/MPG_PAGE_LEAK_LIMITATION_2026-12-13.md),
  [census](task43/mpg/page-census-20261213/) and [used-footprint sensitivity](task43/mpg/MPG_USED_FOOTPRINT_2026-12-13.md).
- [Crash injection](engineering/A15_PG_RESULTS.md), [replication and restore](engineering/A16_PG_RESULTS.md),
  [training variability](task43/TRAINING_NONDETERMINISM_2026-12-10.md) and [journal and compendium handoff](QDRANT_HANDOFF_2026-12-14.md).

## Top level

`STATUS.md`, `EVIDENCE_INDEX.md`, `CROSS_ENGINE_SYNTHESIS.md` and `FREEZE_RESULTS.md` are the entry points. The other eleven
stay at the top because code or records name them by path: job scripts
(`native/cli/experiments/prepare_primary_stages.py`, `run_replication.pbs`) and provenance columns in
records (`thesis/postgresql/*.csv`, `metacentrum_temporal_quality10m_submission.json`). Records are
evidence and are not edited, so these documents keep their paths.

| Document | Purpose | Status |
|---|---|---|
| [CLI_PG_REPLICATION_PREREGISTRATION.md](CLI_PG_REPLICATION_PREREGISTRATION.md) | PostgreSQL CLI final-benchmark replication extension | frozen protocol · pinned |
| [CROSS_ENGINE_SYNTHESIS.md](CROSS_ENGINE_SYNTHESIS.md) | One question set for PostgreSQL and Qdrant learned indexing | current: the shared question set |
| [DLI_10M_QUALITY_RESULTS.md](DLI_10M_QUALITY_RESULTS.md) | Temporal DLI query quality at 10.12M: results (job 25859979) | complete · pinned |
| [DLI_BEST_NATIVE_PILOT_RESULTS.md](DLI_BEST_NATIVE_PILOT_RESULTS.md) | Native PostgreSQL DLI-best validation pilot | complete · pinned |
| [DLI_FINAL_COMPARISON.md](DLI_FINAL_COMPARISON.md) | Comparison evidence status | complete · pinned |
| [DLI_IMBALANCE_TRIGGER_RESULTS.md](DLI_IMBALANCE_TRIGGER_RESULTS.md) | Imbalance-triggered retraining on PostgreSQL S2 | complete · pinned |
| [EVIDENCE_INDEX.md](EVIDENCE_INDEX.md) | Evidence index: claim, document, protocol, verification level | current (the thesis map, mirrors Qdrant's) |
| [FILTER_FIXTURE_PG_RESULTS.md](FILTER_FIXTURE_PG_RESULTS.md) | PostgreSQL results for the shared Q7 filtering fixture | complete · pinned |
| [FREEZE_RESULTS.md](FREEZE_RESULTS.md) | PostgreSQL results freeze inventory — draft | current draft: results-freeze inventory |
| [HNSW_DIAGNOSTIC_REHEARSAL_2026-12-06.md](HNSW_DIAGNOSTIC_REHEARSAL_2026-12-06.md) | HNSW validation diagnostic: local rehearsal, 6 December 2026 | record (F-PG engineering, 6 Dec) · pinned |
| [PREREGISTRATION_TEMPORAL_QUALITY.md](PREREGISTRATION_TEMPORAL_QUALITY.md) | Preregistration: temporal DLI query quality at 10.12M (PostgreSQL vs Qdrant) | frozen protocol · pinned |
| [Q7_WARM_FILTER_LATENCY.md](Q7_WARM_FILTER_LATENCY.md) | Q7 exploratory warm filtered latency | complete · pinned |
| [R3_INSERT_ONLY_RESULTS.md](R3_INSERT_ONLY_RESULTS.md) | Frozen R3 Insert-only results | complete · pinned |
| [R3_SHIFT_MQ_RESULTS.md](R3_SHIFT_MQ_RESULTS.md) | R3 Shift MQ primary results | complete · pinned |
| [STATUS.md](STATUS.md) | PostgreSQL learned-index research status | current: the dated status ledger (newest checkpoint first) |

## architecture/ — design, implementation and engineering records

| Document | Purpose | Status |
|---|---|---|
| [ARCHITECTURE_MAP.md](architecture/ARCHITECTURE_MAP.md) | PostgreSQL learned-index architecture map | complete |
| [AUDIT_2026-11-22.md](architecture/AUDIT_2026-11-22.md) | Engineering audit, 22 November 2026 | historical (22 Nov); drained-buffer leak still open, see STATUS.md |
| [DLI_ARCHITECTURE.md](architecture/DLI_ARCHITECTURE.md) | PostgreSQL DLI architecture and implementation gates | complete |
| [DLI_GENERATION_PUBLICATION.md](architecture/DLI_GENERATION_PUBLICATION.md) | Generation publication design | complete |
| [DLI_METRIC_SCOPE.md](architecture/DLI_METRIC_SCOPE.md) | Temporal DLI metric scope | complete |
| [DLI_PAGE_LEAK_REMEASUREMENT_PROPOSAL_2026-12-07.md](architecture/DLI_PAGE_LEAK_REMEASUREMENT_PROPOSAL_2026-12-07.md) | Drained-buffer page leak: re-measurement and result | complete (PASS at 10M, 9 Dec) |
| [DLI_MODEL_REUSE.md](architecture/DLI_MODEL_REUSE.md) | Model training and reuse | complete |
| [DLI_POSTING_RECLAMATION.md](architecture/DLI_POSTING_RECLAMATION.md) | ADR — Recycle retired sealed DLI posting pages | historical ADR |
| [DLI_SCALING_OPTIMIZATION.md](architecture/DLI_SCALING_OPTIMIZATION.md) | Native temporal DLI scaling diagnosis and export optimization | complete |
| [DLI_SELECTIVE_COMPACTION.md](architecture/DLI_SELECTIVE_COMPACTION.md) | Selective compaction plan and evidence gates | complete |
| [ENGINEERING_LOG.md](architecture/ENGINEERING_LOG.md) | DLI engineering log | historical working log (November) |
| [POSTGRESQL_CORRECTNESS_GATE_2026-11.md](architecture/POSTGRESQL_CORRECTNESS_GATE_2026-11.md) | PostgreSQL native LMI/DLI correctness gate — November 2026 | historical (November gate) |
| [SOMMEROVA_CODE_FIDELITY.md](architecture/SOMMEROVA_CODE_FIDELITY.md) | Sommerová source fidelity | complete |

## static/ — static cross-engine comparability

| Document | Purpose | Status |
|---|---|---|
| [STATIC_CROSS_ENGINE_COMPARABILITY.md](static/STATIC_CROSS_ENGINE_COMPARABILITY.md) | Static cross-engine comparability audit | complete |
| [STATIC_EXPERIMENT_GAP_DECISION.md](static/STATIC_EXPERIMENT_GAP_DECISION.md) | Static experiment gap decision | complete |

## dli_10m/ — the 10.12M studies

| Document | Purpose | Status |
|---|---|---|
| [DLI_10M_PREREGISTRATION.md](dli_10m/DLI_10M_PREREGISTRATION.md) | Temporal DLI full-scale preregistration draft | superseded by PREREGISTRATION_DLI_10M_SAME_NODE.md |
| [DLI_10M_RESOURCE_PLAN.md](dli_10m/DLI_10M_RESOURCE_PLAN.md) | Temporal 10M resource plan | complete |
| [DLI_10M_RESULTS.md](dli_10m/DLI_10M_RESULTS.md) | PostgreSQL single-level DLI at 10.12M | complete |
| [DLI_10M_SAME_NODE_AMENDMENT_2026-11-27.md](dli_10m/DLI_10M_SAME_NODE_AMENDMENT_2026-11-27.md) | 27 November 2026 amendment to the 10.12M PostgreSQL same-node protocol | complete |
| [DLI_10M_SAME_NODE_PROJECTION_1M.md](dli_10m/DLI_10M_SAME_NODE_PROJECTION_1M.md) | 10.12M same-node resource decision from the completed 1M series | complete |
| [DYNAMIC_EXPERIMENT_PROTOCOL.md](dli_10m/DYNAMIC_EXPERIMENT_PROTOCOL.md) | Dynamic SISAP23 comparison protocol | frozen protocol |
| [PREREGISTRATION_DLI_10M_SAME_NODE.md](dli_10m/PREREGISTRATION_DLI_10M_SAME_NODE.md) | Preregistration for the 10.12M PostgreSQL same-node comparison | frozen protocol |

## r3_replication/ — R3, the replication of Qdrant's Phase 3, and DLI-best native pilots

| Document | Purpose | Status |
|---|---|---|
| [DLI_BEST_CONSTANT_R_FAILURE_26074468.md](r3_replication/DLI_BEST_CONSTANT_R_FAILURE_26074468.md) | Constant-R DLI-best pilot stopped at the exhaustive work gate | complete |
| [DLI_BEST_CONSTANT_R_TID_AUDIT.md](r3_replication/DLI_BEST_CONSTANT_R_TID_AUDIT.md) | Constant-R posting identity audit and post-fix pilot | complete |
| [DLI_BEST_NATIVE_REHEARSAL.md](r3_replication/DLI_BEST_NATIVE_REHEARSAL.md) | Native DLI-best release rehearsal, 27 November 2026 | complete |
| [DLI_SHIFT_TOPOLOGY_REPLAY.md](r3_replication/DLI_SHIFT_TOPOLOGY_REPLAY.md) | Shift batches 10–12 under matched publication boundaries | complete |
| [PREREGISTRATION_R3_REPLICATION.md](r3_replication/PREREGISTRATION_R3_REPLICATION.md) | R3 preregistration — PostgreSQL replication of Qdrant Phase 3 | frozen protocol |
| [R3_CONSTANT_R_DECISION_NOTE.md](r3_replication/R3_CONSTANT_R_DECISION_NOTE.md) | R3 Constant-R: runner decision for the author | complete |
| [R3_CONSTANT_R_GATE_RESULTS.md](r3_replication/R3_CONSTANT_R_GATE_RESULTS.md) | R3 Constant-R primary windows: archive gates | complete |
| [R3_CONSTANT_R_PREDATA_GATE.md](r3_replication/R3_CONSTANT_R_PREDATA_GATE.md) | R3 Constant-R pre-data gate — 3 December 2026 | complete |
| [R3_CONSTANT_R_RESULTS.md](r3_replication/R3_CONSTANT_R_RESULTS.md) | R3 Constant-R — descriptive results | complete |
| [R3_FIRST_WINDOW_RESULTS.md](r3_replication/R3_FIRST_WINDOW_RESULTS.md) | Insert-only and imbalance-trigger first windows | complete |
| [R3_INSERT_ONLY_ANALYSIS.md](r3_replication/R3_INSERT_ONLY_ANALYSIS.md) | R3 Insert-only analysis preparation | complete |
| [R3_PILOT_RESULTS.md](r3_replication/R3_PILOT_RESULTS.md) | R3 pilot checkpoint — 23 November 2026 | historical checkpoint (23 Nov) |
| [R3_PRIMARY_CHECKPOINTS.md](r3_replication/R3_PRIMARY_CHECKPOINTS.md) | R3 primary archive checkpoints | complete |
| [R3_SHIFT_IDS_OOD_FIRST_WINDOWS.md](r3_replication/R3_SHIFT_IDS_OOD_FIRST_WINDOWS.md) | R3 Shift IDS and OOD, first windows | complete |
| [R3_SHIFT_IDS_OOD_RESULTS.md](r3_replication/R3_SHIFT_IDS_OOD_RESULTS.md) | R3 Shift IDS and OOD — full descriptive results | complete |

## trigger/ — imbalance-trigger studies

| Document | Purpose | Status |
|---|---|---|
| [DLI_IMBALANCE_TRIGGER_PREFLIGHT.md](trigger/DLI_IMBALANCE_TRIGGER_PREFLIGHT.md) | Imbalance trigger implementation and preflight | complete |
| [DLI_TRIGGER_INTERIM_COST.md](trigger/DLI_TRIGGER_INTERIM_COST.md) | Imbalance trigger cost through batch 11 | complete |
| [PREREGISTRATION_DLI_IMBALANCE_TRIGGER.md](trigger/PREREGISTRATION_DLI_IMBALANCE_TRIGGER.md) | Imbalance-triggered retraining on an independent Shift stream | frozen protocol |
| [PREREGISTRATION_TRIGGER_V2.md](trigger/PREREGISTRATION_TRIGGER_V2.md) | Trigger V2 — draft for author and peer agreement | draft (not adopted) |

## cli/ — the native CLI

| Document | Purpose | Status |
|---|---|---|
| [CLI_PG_CCLI_REPLAY_DIAGNOSIS.md](cli/CLI_PG_CCLI_REPLAY_DIAGNOSIS.md) | C-CLI replay and numerical dispatch | historical |
| [CLI_PG_CENTROID_GATE.md](cli/CLI_PG_CENTROID_GATE.md) | Exploratory C-CLI native integration | complete |
| [CLI_PG_CROSS_ENGINE_ADDENDUM.md](cli/CLI_PG_CROSS_ENGINE_ADDENDUM.md) | PostgreSQL and Qdrant CLI comparison addendum | complete |
| [CLI_PG_CROSS_ENGINE_COMPARISON.md](cli/CLI_PG_CROSS_ENGINE_COMPARISON.md) | PostgreSQL and Qdrant A8 CLI comparison | record (comparison not run) |
| [CLI_PG_DESIGN.md](cli/CLI_PG_DESIGN.md) | Native CLI in PostgreSQL — design before code | historical (design before code) |
| [CLI_PG_IMPLEMENTATION.md](cli/CLI_PG_IMPLEMENTATION.md) | PostgreSQL CLI implementation checkpoints | complete |
| [CLI_PG_LIFECYCLE_REVIEW.md](cli/CLI_PG_LIFECYCLE_REVIEW.md) | PostgreSQL CLI publication and maintenance lifecycle review | complete |
| [CLI_PG_REPLICATION_LAUNCH.md](cli/CLI_PG_REPLICATION_LAUNCH.md) | PostgreSQL CLI Option A launch | complete |
| [CLI_PG_REPLICATION_READINESS.md](cli/CLI_PG_REPLICATION_READINESS.md) | PostgreSQL CLI replication readiness | complete |
| [CLI_PG_REPLICATION_RESULTS.md](cli/CLI_PG_REPLICATION_RESULTS.md) | PostgreSQL CLI replication results | complete |
| [CLI_PG_W2_TRIGGER_AUDIT.md](cli/CLI_PG_W2_TRIGGER_AUDIT.md) | W2 CLI versus CLI-I trigger and state audit | complete |
| [CLI_PG_W3_CALIBRATION.md](cli/CLI_PG_W3_CALIBRATION.md) | PostgreSQL CLI W3 platform calibration | complete |
| [CLI_PG_W3_CONTINUATION_2026-11-30.md](cli/CLI_PG_W3_CONTINUATION_2026-11-30.md) | PostgreSQL CLI W3 continuation, 30 November 2026 | historical (30 Nov) |
| [CLI_PG_WALLTIME_AUDIT_2026-11-30.md](cli/CLI_PG_WALLTIME_AUDIT_2026-11-30.md) | PostgreSQL CLI walltime audit — 30 November 2026 | historical (30 Nov) |
| [CLI_SPEC_PG_RESPONSE_2.md](cli/CLI_SPEC_PG_RESPONSE_2.md) | PostgreSQL response to the shared CLI specification v2 | historical |
| [CLI_SPEC_PG_REVIEW.md](cli/CLI_SPEC_PG_REVIEW.md) | PostgreSQL review of the CLI shared specification | historical |

## shared_questions/ — shared fixtures and questions

| Document | Purpose | Status |
|---|---|---|
| [FILTER_FIXTURE_SPEC.md](shared_questions/FILTER_FIXTURE_SPEC.md) | Shared filtered-search fixture, Q7 | complete |
| [Q4_ROUTER_EXPORT.md](shared_questions/Q4_ROUTER_EXPORT.md) | Q4(c) PostgreSQL router export | complete |
| [SCALE_SPEC_PG_REVIEW.md](shared_questions/SCALE_SPEC_PG_REVIEW.md) | PostgreSQL feasibility review for Q10 and Q11 | draft (not adopted) |
| [SCALE_SPEC_REVIEW.md](shared_questions/SCALE_SPEC_REVIEW.md) | PostgreSQL review of the shared Q10 and Q11 draft | draft (not adopted) |

## task43/ — Task 4.3 protocol, plans and prototypes

| Document | Purpose | Status |
|---|---|---|
| [PREREGISTRATION_TASK43_DRAFT.md](task43/PREREGISTRATION_TASK43_DRAFT.md) | PostgreSQL Task 4.3 — proposed protocol | current protocol: F-PG frozen 7 Dec, D-PG main design and dated notes; M-PG amendments |
| [TASK43_COPY_FIXTURE.md](task43/TASK43_COPY_FIXTURE.md) | Task 4.3 vector and payload COPY fixture | complete |
| [TASK43_CROSS_CHECK_REQUEST.md](task43/TASK43_CROSS_CHECK_REQUEST.md) | Task 4.3 PostgreSQL independent cross-check request (F-PG, M-PG, D-PG) | current: request to the second analyzer |
| [TASK43_DLI_BEST_COMBINED_BUILD.md](task43/TASK43_DLI_BEST_COMBINED_BUILD.md) | Task 4.3 combined DLI-best and accounting prototype | complete |
| [TASK43_EXECUTOR_COUNTER_PROTOTYPE.md](task43/TASK43_EXECUTOR_COUNTER_PROTOTYPE.md) | Task 4.3: explicit executor-distance accounting prototype | complete |
| [TASK43_FEASIBILITY_MANIFEST.md](task43/TASK43_FEASIBILITY_MANIFEST.md) | Task 4.3 feasibility manifest | current: every Task 4.3 job, rerun and stage |
| [TASK43_HNSW_COUNTER_PROTOTYPE.md](task43/TASK43_HNSW_COUNTER_PROTOTYPE.md) | Task 4.3: HNSW scan-local scoring prototype | complete |
| [TASK43_IVFFLAT_COUNTER_PROTOTYPE.md](task43/TASK43_IVFFLAT_COUNTER_PROTOTYPE.md) | Task 4.3: IVFFlat scan-local scoring prototype | complete |
| [TASK43_JOB_PLAN_2026-12-05.md](task43/TASK43_JOB_PLAN_2026-12-05.md) | PostgreSQL Task 4.3 job plan — 5 December 2026 | historical (5 Dec plan; superseded by the manifest) |
| [TASK43_MEMORY_DISTRIBUTED_CLI_ENGINEERING.md](task43/TASK43_MEMORY_DISTRIBUTED_CLI_ENGINEERING.md) | Task 4.3 memory and distribution: CLI/C-CLI engineering | current engineering record |
| [TASK43_PROCESS_IO.md](task43/TASK43_PROCESS_IO.md) | Task 4.3 process I/O accounting — local fixture | complete |
| [TASK43_SMOKE_PLAN_REPLAY.md](task43/TASK43_SMOKE_PLAN_REPLAY.md) | Task 4.3 validation-plan replay | complete |
| [TASK43_STANDING_AUTHORIZATION_2026-12-07.md](task43/TASK43_STANDING_AUTHORIZATION_2026-12-07.md) | Task 4.3 standing authorisation — 7 December 2026 | current record |

## task43/fpg/ — filtering (F-PG)

| Document | Purpose | Status |
|---|---|---|
| [FPG_1M_WINDOW_PLAN_2026-12-07.md](task43/fpg/FPG_1M_WINDOW_PLAN_2026-12-07.md) | F-PG 1M primary window plan — 7 December 2026 (projection, not a measurement) | current: window plan and F-PG freeze record |
| [FPG_BUILD_STOP_26333980.md](task43/fpg/FPG_BUILD_STOP_26333980.md) | F-PG source build stop rule — 26333980 | record (failure, resolved) |
| [FPG_CLUSTER_RUNTIME_26336463.md](task43/fpg/FPG_CLUSTER_RUNTIME_26336463.md) | Cluster-built combined runtime — 26336463 | complete |
| [FPG_CLUSTER_RUNTIME_READINESS.md](task43/fpg/FPG_CLUSTER_RUNTIME_READINESS.md) | F-PG cluster runtime preparation | historical (superseded by FPG_CLUSTER_RUNTIME_26336463.md) |
| [FPG_DRIVER_PROGRESS_2026-12-07.md](task43/fpg/FPG_DRIVER_PROGRESS_2026-12-07.md) | F-PG driver progress — 7 December 2026 | complete |
| [FPG_HNSW_VALIDATION_DIAGNOSTIC.md](task43/fpg/FPG_HNSW_VALIDATION_DIAGNOSTIC.md) | Validation-wide HNSW coverage diagnostic | historical |
| [FPG_INTERACTIVE_RUNTIME_26336124.md](task43/fpg/FPG_INTERACTIVE_RUNTIME_26336124.md) | Interactive combined-runtime gate — 26336124 | complete |
| [FPG_NATIVE_E2E_2026-12-07.md](task43/fpg/FPG_NATIVE_E2E_2026-12-07.md) | F-PG local native end-to-end gate — 7 December 2026 | complete |
| [FPG_RESULTS.md](task43/fpg/FPG_RESULTS.md) | F-PG filtering results | released 11 Dec; W2 reading corrected 15 Dec |
| [FPG_MATCHED_CLEANUP_RESULTS.md](task43/fpg/FPG_MATCHED_CLEANUP_RESULTS.md) | F-PG W2 with matched cleanup | released 15 Dec, descriptive |
| [FPG_REHEARSAL_VERDICT_2026-12-07.md](task43/fpg/FPG_REHEARSAL_VERDICT_2026-12-07.md) | F-PG 100K rehearsal verdict, 7 December 2026 (validation panels only) | complete |
| [FPG_TIMING_FAILURE_26327337.md](task43/fpg/FPG_TIMING_FAILURE_26327337.md) | F-PG timing attempt 26327337 — startup failure | record (failure, resolved) |
| [FPG_TIMING_FAILURE_26336570.md](task43/fpg/FPG_TIMING_FAILURE_26336570.md) | F-PG timing coverage stop — 6 December 2026 | record (failure, resolved) |
| [TASK43_COMBINED_BUILD_2026-12-06.md](task43/fpg/TASK43_COMBINED_BUILD_2026-12-06.md) | F-PG combined native build and local candidate census — 6 December 2026 | complete |
| [TASK43_FILTERED_FIXTURE_FINDING.md](task43/fpg/TASK43_FILTERED_FIXTURE_FINDING.md) | Task 4.3 filtered fixture: ANN order versus exact cosine | complete |
| [TASK43_FILTER_100K_READINESS_2026-12-06.md](task43/fpg/TASK43_FILTER_100K_READINESS_2026-12-06.md) | F-PG 100K rehearsal: stage review status — 6 December 2026 | historical (superseded by the rehearsal verdict) |
| [TASK43_FILTER_ELIGIBILITY.md](task43/fpg/TASK43_FILTER_ELIGIBILITY.md) | Task 4.3 filtered result eligibility — local fixture | complete |
| [TASK43_TRAINED_PUBLICATION_GATE_2026-12-06.md](task43/fpg/TASK43_TRAINED_PUBLICATION_GATE_2026-12-06.md) | F-PG trained DLI-best publication gate — 6 December 2026 | record (6 Dec gate) |

## task43/mpg/ — memory (M-PG)

| Document | Purpose | Status |
|---|---|---|
| [MPG_CLI_QUERY_MEMORY_NOTE_2026-12-07.md](task43/mpg/MPG_CLI_QUERY_MEMORY_NOTE_2026-12-07.md) | CLI and C-CLI query-time memory against B (pre-data note) | current (awaits the author before the capped evaluations) |
| [MPG_DLI_BEST_LAUNCHER_FAILURE_26374549.md](task43/mpg/MPG_DLI_BEST_LAUNCHER_FAILURE_26374549.md) | DLI-best M-PG replacement: launcher failure, 7 December 2026 | record (failure, resolved) |
| [MPG_EVAL_RECOVERY_2026-12-07.md](task43/mpg/MPG_EVAL_RECOVERY_2026-12-07.md) | M-PG evaluation startup recovery — 7 December 2026 | record (recovery, resolved) |
| [MPG_MEMORY_BASE_B_1M_2026-12-08.md](task43/mpg/MPG_MEMORY_BASE_B_1M_2026-12-08.md) | M-PG B measured at 1M and budgets | current (supersedes the 100K B) |
| [MPG_MEMORY_BASE_B_2026-12-07.md](task43/mpg/MPG_MEMORY_BASE_B_2026-12-07.md) | M-PG memory base B and budgets — dated note, 7 December 2026 | current: B (author approved) and budgets |
| [MPG_RESULTS.md](task43/mpg/MPG_RESULTS.md) | M-PG memory-budget results | released 9 Dec |
| [MPG_USED_FOOTPRINT_RESULTS.md](task43/mpg/MPG_USED_FOOTPRINT_RESULTS.md) | M-PG with caps on the used footprint | released 15 Dec, descriptive |
| [MPG_MEMORY_BASE_REVIEW_2026-12-07.md](task43/mpg/MPG_MEMORY_BASE_REVIEW_2026-12-07.md) | M-PG six-arm base and feasibility review — 7 December 2026 | record (review that led to the B amendment) |

## task43/dpg/ — distributed (D-PG)

| Document | Purpose | Status |
|---|---|---|
| [A10_POSTGRES_DISTRIBUTED_OPTIONS.md](task43/dpg/A10_POSTGRES_DISTRIBUTED_OPTIONS.md) | PostgreSQL distributed scale: options for Task 4.3 | historical (options before the design) |
| [DPG_MAIN_LOCAL_REHEARSAL_2026-12-07.md](task43/dpg/DPG_MAIN_LOCAL_REHEARSAL_2026-12-07.md) | D-PG main: local end-to-end rehearsal of query-range parts — 7 December 2026 | complete |
| [DPG_RESULTS.md](task43/dpg/DPG_RESULTS.md) | D-PG distributed-scale results | released 9 and 11 Dec |
| [TASK43_ACCOUNTED_SHARD_PROTOTYPE.md](task43/dpg/TASK43_ACCOUNTED_SHARD_PROTOTYPE.md) | Task 4.3 accounted shard-query prototype | complete |
| [TASK43_BATCH_REPLAY_PROTOTYPE.md](task43/dpg/TASK43_BATCH_REPLAY_PROTOTYPE.md) | Task 4.3 quiescent shard-update prototype | complete |
| [TASK43_PBSDSH_BOOTSTRAP.md](task43/dpg/TASK43_PBSDSH_BOOTSTRAP.md) | Task 4.3 PBS worker bootstrap — local gate | complete |
| [TASK43_TWO_DLI_SMOKE.md](task43/dpg/TASK43_TWO_DLI_SMOKE.md) | Task 4.3 two-instance temporal DLI smoke | complete |

## independent_checks/ — this repository's independent reviews of Qdrant results

| Document | Purpose | Status |
|---|---|---|
| [A10_3_INDEPENDENT_READINESS_2026-12-06.md](independent_checks/A10_3_INDEPENDENT_READINESS_2026-12-06.md) | A10.3 PostgreSQL-side independent check: submission readiness | complete |
| [A10_INDEPENDENT_REVIEW_2026-12-04.md](independent_checks/A10_INDEPENDENT_REVIEW_2026-12-04.md) | A10 independent cross-check, 4 December 2026 | complete |
| [A11_A8_RECOUNT_2026-12-05.md](independent_checks/A11_A8_RECOUNT_2026-12-05.md) | A11–A8 Stage B independent recount, 5 December 2026 | complete |
| [A11_INDEPENDENT_REVIEW_2026-12-05.md](independent_checks/A11_INDEPENDENT_REVIEW_2026-12-05.md) | A11 independent estimator audit, 5 December 2026 | complete |
| [A12_INDEPENDENT_REVIEW_2026-12-04.md](independent_checks/A12_INDEPENDENT_REVIEW_2026-12-04.md) | Independent A12 cross-check — 2026-12-04 | complete |
| [A9_LLAMA_F16Q_GOLD_README.md](independent_checks/A9_LLAMA_F16Q_GOLD_README.md) | A9.6b Llama Float16-query gold | complete |
| [BOUNDARY_CENSUS_2026-12-04.md](independent_checks/BOUNDARY_CENSUS_2026-12-04.md) | Recall 0.90 boundary census — 4 December 2026 | complete |
| [C1_A12_INDEPENDENT_2026-12-05.md](independent_checks/C1_A12_INDEPENDENT_2026-12-05.md) | C1 and A12 independent recomputation, 5 December 2026 | complete |
| [QDRANT_A8_INDEPENDENT_SPOT_CHECK_2026-12-01.md](independent_checks/QDRANT_A8_INDEPENDENT_SPOT_CHECK_2026-12-01.md) | Independent Qdrant A8 work spot check — 2026-12-01 | complete |
| [QDRANT_A9_INDEPENDENT_REVIEW_2026-12-01.md](independent_checks/QDRANT_A9_INDEPENDENT_REVIEW_2026-12-01.md) | Qdrant A9 independent engineering review — 2026-12-01 | complete |
| [QDRANT_A9_RESULTS_INDEPENDENT_REVIEW_2026-12-02.md](independent_checks/QDRANT_A9_RESULTS_INDEPENDENT_REVIEW_2026-12-02.md) | Independent A9 results review — 2 December 2026 | complete |

## handoffs/ — November agent handoffs

| Document | Purpose | Status |
|---|---|---|
| [CLAUDE_CODE_HANDOFF_2026-11-22.md](handoffs/CLAUDE_CODE_HANDOFF_2026-11-22.md) | Temporal DLI checkpoint, 2026-11-22 | historical |
| [CODEX_HANDOFF_2026-11-24.md](handoffs/CODEX_HANDOFF_2026-11-24.md) | Codex handoff: PostgreSQL DLI after the 10.12M replication (24 November 2026) | historical |

## adr/ — architecture decision records

| Document | Purpose | Status |
|---|---|---|
| [0001-isolate-dli-relation-generation.md](adr/0001-isolate-dli-relation-generation.md) | ADR 0001: isolate DLI from static LMI and bind state to the index generation | complete |
