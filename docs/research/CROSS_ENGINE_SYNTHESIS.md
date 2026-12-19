# One question set for PostgreSQL and Qdrant learned indexing

Thesis Task 4. Task 4.1 examines PostgreSQL's index access method, WAL,
MVCC and planner. Task 4.2 examines Qdrant's native segment, routing and
maintenance integration. Task 4.3 compares algorithms under shared inputs
and makes system-specific trade-offs visible.

For common R3 questions the Phase 3 plan starts from the same 1M CLIP-768
Float16 source and seed 20261121. Match live-ID ledgers and query payloads
before pairing. Test panels have 1,000 queries and validation panels 32.
Report actual vectors scored at mean Recall@30 = 0.90 (W@0.90) and mean
Recall@30 at nominal 50K wherever the measured grid supports them. A curve
can fail to bracket the target. Never extrapolate. If a protocol uses other
cohorts or metrics, record that below. Keep cross-engine work and
within-engine latency separate. Record gold representation, tie treatment,
and run provenance. A probe count is a control setting.

Qdrant's [uniform-questions reference](https://github.com/nico-occhino/qdrant/blob/33140583f953eabedc52b626a0047a1a714c56a5/research/dli/uniform/UNIFORM_QUESTIONS.md)
was read at commit 33140583f953eabedc52b626a0047a1a714c56a5.
SHA-256 f19130bd42f1297c1e863d8555980df86e88293ad7fb1e5a3b4829e75b282589.
This pins the document and its reported status, not new benchmark outcomes.

## Released results, 7 December 2026 (PostgreSQL column updated 14 December 2026)

Updated on 7 December 2026 with **released** results only (reported after their verification, from both engines);
everything else is marked pending. Qdrant entries are copied from Qdrant's
[evidence index](https://github.com/nico-occhino/qdrant/blob/b65ad2bc6a2a338b96ee57c47ad2f2072e6994a9/research/EVIDENCE_INDEX.md) at revision `b65ad2bc6a2a338b96ee57c47ad2f2072e6994a9` (SHA-256
`3799f178db724bfa700bd2cff66e4a1aeee287e56f8a2044429af209f33c6830`), whose cited documents govern; verification
levels are that index's (2A: preregistered with two-analyzer agreement; P: preregistered, single analysis; D:
descriptive; E: engineering test). PostgreSQL entries cite this repository's released reports. The Q sections below
keep their protocol text; where a status line there is older than this table, this table governs.

| Study | PostgreSQL (released) | Qdrant (released) | State |
|---|---|---|---|
| Q1 multi-level penalty, 10M | E1/static 2.35 [1.88, 3.19] ([10.12M quality](DLI_10M_QUALITY_RESULTS.md)) | 2.40 [2.03, 2.79] | both released; penalty reproduces (Q1) |
| Q2 retraining under drift, Shift MQ | +10.31 pp [10.05, 10.57] at 50K ([Shift MQ](R3_SHIFT_MQ_RESULTS.md)) | +11.44 pp | both released |
| Shift IDS/OOD (descriptive) | IDS +7.36 pp [7.15, 7.56], OOD +7.15 pp [6.95, 7.36] at 50K ([IDS/OOD](r3_replication/R3_SHIFT_IDS_OOD_RESULTS.md)) | IDS +7.28 pp [7.09, 7.47], OOD +8.54 pp [8.32, 8.76] (as quoted there) | both released, descriptive |
| Q3 Insert-only | all 21 snapshots within ±2 pp of Qdrant at 50K; W@0.90 E1 28,582 vs 29,102 ([Insert-only](R3_INSERT_ONLY_RESULTS.md)) | as quoted there | released |
| Q3 Constant-R, E1 (descriptive) | mean Recall@30 at 50K 0.978854 vs Qdrant 0.979619, difference −0.000765 [−0.001305, −0.000224]; work +7.43 [−6.24, +21.09] ([Constant-R](r3_replication/R3_CONSTANT_R_RESULTS.md)) | E1 0.979619 / 35,333.50 (reference job 25859940) | released, descriptive; DLI-best Constant-R has no test-panel result (post-fix validation pilot 26077108 accepted, freeze inventory) |
| Q4 snapshot parity | batch 11 gap 22.50 → 0.21 pp under matched topology ([replay](r3_replication/DLI_SHIFT_TOPOLOGY_REPLAY.md)) | shared routers: agreement ≤ 0.1 pp (Q4, D) | released; reciprocal logit check as in Q4 |
| Q5 imbalance trigger, S2 | 39.4% of the E1R gain recovered; 50% rule unmet ([trigger](DLI_IMBALANCE_TRIGGER_RESULTS.md)) | 21.3%; rule unmet | both released |
| Q6 maintenance under load | five pairs, unlocked writer p99 higher each time (planner branch, not merged) | 16d concurrency fixture | released; not paired across engines |
| Q7 filtering, shared fixture | routed R@30 at 50K 90.31–100% ([fixture](FILTER_FIXTURE_PG_RESULTS.md)); warm timing: exact faster at every measured selectivity ([latency](Q7_WARM_FILTER_LATENCY.md)) | exploratory 300K run only | PostgreSQL released; matched Qdrant fixture run pending |
| Q8 DLI-best vs E1, validation pilots | work ratio 0.9014 (Insert-only), 0.8815 / 0.7788 / 0.7066 (Shift MQ / IDS / OOD) ([pilot](DLI_BEST_NATIVE_PILOT_RESULTS.md)) | 0.614–0.909 over jointly attaining validation snapshots | released (validation only) |
| CLI replication (seed 20261201 plans) | C-CLI/CLI work 0.392 (W1) … 0.610 (W2); CLI-I/CLI 0.728 (W3 ids), 0.862 (W3 mq) ([CLI replication](cli/CLI_PG_REPLICATION_RESULTS.md); [comparison](cli/CLI_PG_CROSS_ENGINE_COMPARISON.md)) | A8: CLI arms beat both DLI variants everywhere; C-CLI beats CLI in every cell (2A) | both released |
| Final benchmark primary (Qdrant §1–§13) | **W3–W5 released 17 Dec** ([results](task43/W3_W5_PG_RESULTS.md); 2A): on W3 DLI-best does 7–32% less work than E1; the 10% claim replicates on `ids` only. 36–83× HNSW's work | DLI-best needs 7–35% less work than E1 at matched recall, 11 of 12 decisions supported (2A); 4–17× a per-batch rebuilt static LMI, 9–35× IVF, about 27× HNSW on insert-only (2A) | both released; directions agree against E1 and HNSW |
| A9 cross-dataset | **Released 16 Dec** ([results](task43/A9_PG_RESULTS.md); 2A): the 10% claim over E1 holds in 5 of 10 cells. AG News and Llama ran later as a [follow-up](task43/METRICS_PG_RESULTS.md) (released 19 Dec): it holds on AG News and fails on Llama. | DLI-best's edge over E1 in 6 of 14 cells (2A) | both released |
| A10.1 filtering / F-PG | **released 11 Dec**: DLI-best < E1 in 11/11 cells (R 0.64–0.87); HNSW leads on W1 wherever decidable; C-CLI 0.31–0.70× DLI-best ([F-PG](task43/fpg/FPG_RESULTS.md); 2A) | DLI-best keeps its edge over E1 down to 10% selectivity; HNSW leads wherever decidable (2A) | both released; directions agree |
| A10.2 memory / M-PG | **released 9 Dec**: answers unchanged under caps; p50 at ¼ F ×1.85 DLI-best … ×16.7 CLI ([M-PG](task43/mpg/MPG_RESULTS.md); 2A) | under a cap DLI-best 125–191× its in-memory latency, HNSW 12–14× (D, cross-checked) | both released; directions agree |
| A10.3 distribution / D-PG | **released 9/11 Dec**: work ×2.18 / ×2.55 (DLI-best, 2 / 4 shards); single-cluster latency ×1.17 / ×1.21, DLI-best 4.6–5.6× HNSW (descriptive) ([D-PG](task43/dpg/DPG_RESULTS.md); 2A + D) | sharding multiplies DLI-best's work 2.2–2.6×; 4 nodes 35% faster than 1; HNSW 6–10× faster (2A; this repository was the second analyzer) | both released; directions agree |
| A11 production-path latency | — | HNSW 12–46× faster than every learned arm (D, 2A) | Qdrant released |
| A12 secondaries | **released 15 Dec**, descriptive ([A12-PG](task43/A12_PG_RESULTS.md); 2A). Harness proxy separate. | amortized break-even and footprints (2A; this repository was the second analyzer) | Qdrant released |
| A14.1 / A14.2 / A14.4 (CLI arms) | — | A12 for CLI; memory: C-CLI degrades like DLI-best, CLI does not fit B + F at f = 1; F-CLI: C-CLI 0.24–0.51× DLI-best's work at s ≥ 0.1 (2A; this repository was the second analyzer) | Qdrant released; PostgreSQL F-PG-CLI released |
| A14.3 distributed CLI | **released 17 Dec** ([results](task43/A14_3_PG_RESULTS.md); 2A): CLI work ×1.37 / ×2.02 on 2 / 4 servers, latency ×0.58 / ×0.60; worse than HNSW throughout | CLI work ×1.41 / ×2.02, latency ×0.77 / ×0.58 ([agreement](a14_independent/README.md)) | both released; all eight scaling decisions match |
| W2 cleanup | Released W2 controls lacked batch VACUUM. With matched cleanup DLI-best does 1.31–1.62× IVFFlat's work; latency splits; HNSW not decidable (2A) | — | [Matched cleanup](task43/fpg/FPG_MATCHED_CLEANUP_RESULTS.md) released 15 Dec, descriptive |
| Memory caps | E1 and DLI-best caps include leaked and reusable pages. On the used footprint, warm p50 at ¼ rises ×2.91 (E1) and ×4.04 (DLI-best) over the released cap (2A) | — | [Used footprint](task43/mpg/MPG_USED_FOOTPRINT_RESULTS.md) released 15 Dec, descriptive |
| Page reuse (PostgreSQL only) | **released 17 Dec** ([results](task43/PAGE_REUSE_RESULTS.md); 2A): index 32–36% smaller on W1 and 11–15% on W2, answers and work identical, latency within ±5% | — | no released study needs a rerun |
| A15 crash injection | Complete at 1M. All 160 learned-arm and 32 HNSW attempts passed recovery checks. C-CLI never reached publication. ([A15-PG](engineering/A15_PG_RESULTS.md); E) | DLI-best 8/8, CLI 32/32, C-CLI 32/32 (E) | Qdrant released. PostgreSQL independent recount agreed across all 24 applicable cells. |
| A16 snapshots and shard transfer | A16-PG at 1M: 10/10 passed (replicas, PITR); logical dump loses learned state ([A16-PG](engineering/A16_PG_RESULTS.md); E) | 8/8 after two defects fixed (E) | both complete (different mechanisms) |
| A13 100M | — | — | pending (data verified, jobs queued) |
| Q10/Q11 shared scale designs | superseded by M-PG and D-PG | superseded by A10.2 and A10.3 | drafts, not run as written |

## Q1. Multi-level penalty at 10M

**Shared protocol.** SISAP23 10,120,191 rows, matched validation rows
900–931 and test rows 9000–9255, official top-30 gold and PostgreSQL exact
sensitivity. Use the prior pinned quality fixture and shared scored-work
frontier. PG measured ten budgets from 10K through 640K with 40K and 57K
bracketing 50K. Report measured points and W@0.90. The trained models and
query conversion differ independently by engine.

**Results and agreement.** PG E1 scored 79,889 vectors at 0.90. Qdrant E1
scored 81,580 versus 34,023 for its static LMI. The PG E1/static ratio was
2.35 [1.88, 3.19] and the Qdrant ratio 2.40 [2.03, 2.79]. The multi-level
penalty reproduces. Strict E1 cross-engine equivalence remains inconclusive
at 0.979 [0.802, 1.300]. The matched topology and different router fits
limit attribution to one component. [10.12M quality results](DLI_10M_QUALITY_RESULTS.md)

## Q2. Retraining under drift

**Shared protocol.** Phase 3 Shift E1 versus E1R over all 20 MQ test
snapshots. Official-plan gold with raw and tie-excluded checks. Use the
shared 1K–80K grid, fixed 50K contrast and no W@0.90 extrapolation. PG
also used 113K–320K to bracket hard late snapshots. IDS/OOD are descriptive.

**Results and agreement.** PG gained +10.31 pp [10.05, 10.57] and Qdrant
+11.44 pp at 50K. Both support retraining under Shift. Qdrant observed
peak level-2 bucket imbalance of 10–16× the mean with reuse versus about
2× with retraining. Only six PG snapshots passed the ±2 pp E1 equivalence
margin. Matching aggregate gains can coexist with different individual
routers and publication timing. [Shift MQ results](R3_SHIFT_MQ_RESULTS.md)

The first descriptive IDS/OOD windows (batches 0–4) yield paired
retraining gains of +2.59 and +2.68 pp in PostgreSQL, versus +2.79 and
+2.64 pp in Qdrant at nominal 50K. The other windows are required for
the full descriptive report. [First-window analysis](r3_replication/R3_SHIFT_IDS_OOD_FIRST_WINDOWS.md)

## Q3. Insert-only and Constant-R

**Shared protocol.** Phase 3 uniform workloads, batches 0–20, matched
test panels and snapshot gold. Use shared DLI grid and work/recall at
0.90/50K. PG also includes same-node IVFFlat and HNSW controls during
growth, and one descriptive Constant-R E1 index-cleanup policy. Treat
pgvector work as unavailable unless actually instrumented.

**Status and results.** All 21 PostgreSQL Insert-only snapshots passed
the frozen ±2 pp E1 equivalence test at 50K against Qdrant. At 1M,
PG E1 scored 28,582 vectors versus 29,102 for Qdrant at W@0.90.
On the same PG node, E1, IVFFlat and small HNSW took 31.651, 46.802
and 10.474 ms at the target. Default HNSW reached 90.18% at ef=30
in 2.164 ms, an upper bound. Fixed-centroid IVFFlat was quicker than
E1 in batches 0–9 and slower in 10–20. The Qdrant Insert-only E1R
gain was +0.54 pp at 50K and its consolidation ratio was 0.841
[0.831, 0.852]. For Constant-R, Qdrant E1V gained +1.20 pp
[1.15, 1.24] at 50K and reduced selected dead share from 30.8% to
7.0%, with 41 extra publications. PG Constant-R (E1, descriptive) is released: see the table above and [Constant-R results](r3_replication/R3_CONSTANT_R_RESULTS.md).
Qdrant soft deletion and PG MVCC/index cleanup generate different
physical posting histories. [Insert-only results](R3_INSERT_ONLY_RESULTS.md)

**HNSW under deletes, descriptive decomposition.** In Qdrant's
final workload series, the elevated system-level HNSW work came
from exhaustively scoring the appendable plain segment below
`indexing_threshold`. Subtracting that tail left roughly 530–650
scores at matched recall across 10–100% deletes, close to the
619-score Insert-only result. The preregistered system cost still
includes the tail. The decomposition supersedes the earlier
graph-degradation interpretation. [Qdrant primary results §3a](https://github.com/nico-occhino/qdrant/blob/55c09fe8000e5cbc3f0037e40d7d8788269074f4/research/dli/final_benchmark/RESULTS_PRIMARY.md#3a-hnsws-unindexed-tail-descriptive-found-2026-12-01-after-the-w3-replication)

pgvector's HNSW insert callback places eligible inserts in the
graph directly. There is no equivalent segment-indexing threshold
in that path. PostgreSQL did run an early Constant-R pilot that
included HNSW, but it did not measure a matched graph-only delete
curve or decompose scoring work under deletes. The PostgreSQL
primary HNSW control covers Insert-only. We therefore have no
PostgreSQL measurement of HNSW graph degradation under deletes.
[pgvector HNSW insertion](https://github.com/pgvector/pgvector/blob/f37c13f68b57d2c3472b2214fbcff699d6d34876/src/hnswinsert.c#L696)
[PostgreSQL R3 pilot](r3_replication/R3_PILOT_RESULTS.md)

## Q4. Snapshot parity

**Shared protocol.** Phase 3 Shift seed 20261121, batches 10–12 before
and after level-3 publication, on MQ validation. Reuse exact gold and live
IDs. Record level populations, budget, realized work and query IDs. This
diagnostic holds topology constant to narrow possible explanations for
the primary difference. Retain 50K and W@0.90 where supported.

**Status and results.** PG matched aggregate topology at all three selected
snapshots in the independent replay. At batch 11 the difference narrowed
from 22.50 pp to 0.21 pp. PG went from 0.6802 to 0.9760 at the same
500,279 live IDs. The Qdrant archived comparator had already published
its level-3 topology. The reciprocal port plans a Qdrant own-schedule
replay, PG-schedule replay (117 matching publication targets/populations)
and PG-router replay. PostgreSQL has now exported the exact original
LMI1 payloads from both schedules at batches 10–12, with all live-ID
and publication hashes checked. Qdrant acknowledged the export. The reciprocal import and logit check
remain pending. [Router export](shared_questions/Q4_ROUTER_EXPORT.md) This snapshot is
consistent with a publication-timing effect. Residual batch-10 gaps need
separate examination of router fitting and selected buckets.
[Topology replay](r3_replication/DLI_SHIFT_TOPOLOGY_REPLAY.md)

## Q5. Imbalance trigger

**Shared protocol.** The direct comparison uses S2, the fresh stream
from source rows 1,000,001–2,000,000, seed 20261127, MQ
test/validation and E1/E1R controls. The trigger fires at ≥8×
maximum-to-mean on the target occupied learned level at level 2 or
above. Match gold, actual scored work, fit time, decisions and observed
max/mean by batch and level. Report W@0.90 and R@30 at 50K. Qdrant's
draft also plans an older S1 Phase 3 replay (seed 20261121) as its
in-sample primary. Keep that result separate from the PostgreSQL S2
comparison. The threshold keeps its frozen value whether it fires or not.

**Status and results.** All seven PostgreSQL S2 windows passed.
Mean MQ R@30 at 50K was 80.83% E1, 82.03% trigger and 83.88% E1R.
One retrain at publication 44 (level 2, 9.868×) recovered 39.4% of
the E1R gain using 12.1% of its trainer wall time. The preregistered
50% recovery criterion was unmet. Per-arm trainer CPU and independent
buffer-ready timestamps are unavailable. Qdrant's same-input S2
job 26075075 was validated after its preregistered rounding
classification and also missed the 50% recovery rule. It recovered
21.3%, with a +0.24 pp gain and 22.8% of E1R's trainer time.
PostgreSQL's one firing was in batch 4, Qdrant's in batch 7. This
supports limited transfer of the fixed threshold. It does not
explain the publication and model differences between engines.
Qdrant's report is pinned at `5850fdbd44a1eb19ba61728e04b0cd19a07e7b84`,
SHA-256 `74d250c04b4496c92d4b99e92a0b1505b488c1109b4721717a06052a560561a9`.
[PostgreSQL trigger results](DLI_IMBALANCE_TRIGGER_RESULTS.md) ·
[Unfrozen V2 draft](trigger/PREREGISTRATION_TRIGGER_V2.md)

## Q6. Maintenance under load

**Protocol.** Both engines record maintenance alongside serving. PG uses a
paced 768d mixed load, both worker modes on one node, fixed trace and
exact/recovery checks, then alternates order. Qdrant's cited concurrence
experiment used a 16d exhaustive fixture. Keep publication/backlog,
discarded fits and writer tails in their original experiments. The 50K
and W@0.90 query-quality endpoints do not apply to this concurrency contrast.

**Status and results.** Across five accepted pairs, the unlocked worker
had higher writer service p99 each time (median +476.89 ms, exact
two-sided sign p = 0.0625). Locked completed 59 publications in every
pair versus 16–25 unlocked. Peak backlog rose from 6K to 55K–58K.
Unlocked discarded 65–77 fits per pair. The 16d Qdrant concurrency
fixture reported 2–14.9% busy fraction. Its concurrency and publication
semantics preclude a paired comparison with this PostgreSQL workload.
[Five-pair replication](https://github.com/nico-occhino/postgresql-learned-indexes/blob/578cf1654a576ba9380d33cd5849100b76de1404/docs/research/DLI_SUSTAINED_MAINTENANCE_RESULTS.md)

**CLI reproducibility limit.** A PostgreSQL C-CLI replay can
publish different centroid bytes and membership when the FAISS CPU
kernel dispatch changes. The historical runs did not log the loaded
kernel, so the exact historical mechanism remains unverified.
Qdrant's own k-means path gave about 0.05% run-to-run variation in its
C-CLI/E1 work ratio on the same-plan W1 pair. That agreement concerns
matched-recall work, and does not quantify PostgreSQL's state variation.
[PostgreSQL replay diagnosis](cli/CLI_PG_CCLI_REPLAY_DIAGNOSIS.md)
[Qdrant A8](https://github.com/nico-occhino/qdrant/blob/b16249a43c1afe59add421d33d4062a85d9e2799/research/dli/final_benchmark/RESULTS_A8_CLI.md)

## Q7. Filtering

**Shared protocol.** The frozen 60K fixture uses 32 held-out corpus queries,
seeded integer predicates at 0.1%, 1%, 10% and 50%, and each engine's own
exact stored-representation top-30. Record recall, underfill, scored work
and predicate enumeration, plus shared work/recall summaries where defined.
[Fixture spec](shared_questions/FILTER_FIXTURE_SPEC.md)

**Status and results.** On the frozen PG fixture, routed R@30 at 50K
was 90.31%, 99.38%, 99.90% and 100% as selectivity rose from 0.1% to 50%.
Routed W@0.90 was 50,088, 26,558, 12,701 and 11,277 scores. Exact
scored 60, 600, 6,000 and 30,000 respectively, while visiting the full
heap. All 128 exhaustive routed comparisons matched exact ordered IDs.
[PostgreSQL shared-fixture results](FILTER_FIXTURE_PG_RESULTS.md)

A separate warm PG timing run found no exact/routed crossover at
10%, 20%, 30% or 50%. Exact was faster at every measured selectivity,
including at 30% and 50% where routing saved distance evaluations.
This scope is one local fixture and its materialized candidate plan.
[Exploratory latency results](Q7_WARM_FILTER_LATENCY.md)

Qdrant's exploratory 300K static-LMI MLP run
used exact indexed payload matches at the two most selective shared
points and got 100% R@10. It got 88.38% and 92.27% with routing at 10%
and 50%. The evidence supports a common selective exact-search hypothesis.
Corpus, k, and heap versus indexed-payload enumeration differ. The shared
fixture comparison awaits the matched Qdrant run. The Qdrant
port plans native LMI/DLI payload prefiltering and filtered HNSW.
Qdrant
exploratory result SHA-256 is
9042bacc48ff27be5c4875a56e2ecda690744e978f3ef544adc8dd1b79912b68.

## Q8. DLI-best versus E1

**Shared protocol.** Phase 3 plans and validation panels only, seed
20261121. Compare E1 against E1 plus threshold rebuild, consolidation
and population-proportional allocation. Run the policy replay shared
grid and 2M full search, pin work per row to an independent allocator
and report W@0.90, attainment and 50K recall. PG criterion 3 uses exact
SQL over PG's stored representation and records raw-source sensitivity.

**Status and results.** Qdrant matched native proportional to offline
control in every work row. It measured 0.614–0.909 DLI-best/E1 ratios
over jointly attaining validation snapshots. Insert-only and Shift failed
the preregistered 0.995 full-search gate when raw Float16 gold disagreed
with cosine-normalized Float16 storage. Constant-R passed. PG threshold
rebuild, consolidation and proportional allocation passed controlled local
gates. The three batch-0 rehearsals also passed, with Recall@30 = 1.000 against
stored-halfvec exact gold in each panel. The PG Constant-R job 26074468 failed the exhaustive work gate in
E1 before DLI-best started. Batch 11 had 100,130 non-tombstoned
postings for 100,000 heap-live IDs. The Constant-R retry failed separately
in DLI-best at batch 4. The controlled local replay reproduced
135 retained dead TIDs from cleanup-lock contention. The post-fix
runner adds a logged, bounded VACUUM follow-up before publication and
keeps the original exhaustive gate. Post-fix validation job 26077108 was accepted (freeze inventory);
no DLI-best Constant-R test-panel result exists. [TID audit](r3_replication/DLI_BEST_CONSTANT_R_TID_AUDIT.md)
Insert-only and Shift passed their gates.
Work ratios versus E1 at 0.90 validation recall were 0.9014 on Insert-only
and 0.8815 (MQ), 0.7788 (IDS), 0.7066 (OOD) on Shift. [PostgreSQL pilot results](DLI_BEST_NATIVE_PILOT_RESULTS.md) [Failure evidence](r3_replication/DLI_BEST_CONSTANT_R_FAILURE_26074468.md) Directional
agreement cannot yet be assessed. Qdrant pilot report revision
34dbeffd7517c829f305c7887859a9544de7c867 and SHA-256
e956d72fbcb8f7347514abbd0f33bdf71ed1be1a852857c5c195812d7df9899d.
[PostgreSQL release rehearsal](r3_replication/DLI_BEST_NATIVE_REHEARSAL.md)

## Q9. Final benchmark

**Protocol status.** The shared subset is deferred. Qdrant's final plan
uses stream seed 20261201, selection seed 20261202, and uniform
query seed 20261203. It uses fresh corpus-row 1,000 test and 64
validation cohorts and stored-representation/tie-aware gold. See the pinned final preregistration
at Qdrant revision 34dbeffd7517c829f305c7887859a9544de7c867, SHA-256
f55bf2117aa19538be046748ba5c8b485871b775228db153fa4bddce5350f1c6.
Qdrant's final campaign has released its primary and A8–A12, A14.1/2/4, A15 and A16 (table above).
PostgreSQL [W3–W5](task43/W3_W5_PG_RESULTS.md) were released on 17 December 2026. The conditional native PostgreSQL
10.12M comparator has its own [protocol](dli_10m/PREREGISTRATION_DLI_10M_SAME_NODE.md)
and [dated resource amendment](dli_10m/DLI_10M_SAME_NODE_AMENDMENT_2026-11-27.md).
The [updated projection](dli_10m/DLI_10M_SAME_NODE_PROJECTION_1M.md) is 42.90 h
including contingency, above the 40 h admission gate.

## Q10. Memory budget (draft)

The proposed common design reuses final 1M I1 at matched recall and
compares each engine's own tail degradation as its memory budget
tightens. PostgreSQL proposed separating its shared buffers from
disk-backed cache in the relative budget and using identical serving
artifacts across limits. Both engines demonstrated v1 file-cache
charging and eviction on the same node with an 8 GiB cap and a
12 GiB file. The PostgreSQL diagnostic observed 2,570 combined
memory-plus-swap limit hits and zero sampled OOM kills in the file
probe. Host PSI and process I/O have different scope from cgroup
v2 metrics. The v2 protocol remains unmet and no Q10 benchmark
or PostgreSQL two-node P0 was run. [Pinned draft, review and P0 evidence](shared_questions/SCALE_SPEC_REVIEW.md)

## Q11. Distributed scale (draft)

The proposed common design holds total resources fixed and places four
stable shards on one, two or four nodes. PostgreSQL's local shard gate
verified all final I1 IDs and published sorted u64 LE hashes. All four
sizes and hashes match the pinned Qdrant manifest exactly. PostgreSQL's two-node preflight was not
submitted after the enforcement stop. No placement or scale results
exist. [Membership and coordinator proposal](shared_questions/SCALE_SPEC_REVIEW.md)

[PostgreSQL feasibility for Q10/Q11](shared_questions/SCALE_SPEC_PG_REVIEW.md)

## CLI comparison under the frozen addendum

On the matching seed-20261201 panels, CLI-I lowers actual work
at G1 Recall@30 = 0.90 in Shift MQ and IDS in both engines.
Constant-R differs. PostgreSQL's CLI and CLI-I have identical
logged state and work, while Qdrant's CLI-I fires once and has
a 1.044 work ratio with an inconclusive native decision. Shift
OOD has incomplete work attainment in PostgreSQL and full
attainment with a native equivalence label in Qdrant. At 50K
scores, PostgreSQL OOD CLI-I loses 0.393 percentage points and
Qdrant's interval spans zero. Exploratory C-CLI lowers observed
scoring work in all five matched C-CLI panels. Same-plan PostgreSQL E1 is
unavailable. The report retains the peer-only E1 comparisons,
both engines' gold conventions and the maintenance evidence.
[Descriptive CLI comparison](cli/CLI_PG_CROSS_ENGINE_COMPARISON.md)
