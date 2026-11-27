# Learned indexing across PostgreSQL and Qdrant

Research checkpoint, 27 November 2026. Cross-engine work is the number of
vectors actually scored. Compare latency only within the same engine and
job. A pgvector probe count or HNSW ef_search setting is an effort control
and cannot substitute for a scored-vector count.

| Question | PostgreSQL evidence | Qdrant evidence | Joint interpretation |
|---|---|---|---|
| Multi-level routing cost at 10.12M | E1 required 79,889 scores at R@30 = 0.90. It took 2.35× the work of the Qdrant static reference (paired 95% CI [1.88, 3.19]). | E1 took 81,580 scores and static LMI took 34,023. Qdrant's E1/static work ratio was 2.40 [2.03, 2.79]. | The E1 penalty reproduces across two independently fitted implementations. The PG/Qdrant E1 work ratio of 0.979 [0.802, 1.300] leaves the preregistered equivalence question inconclusive. |
| Retraining under Shift | R3 MQ, all 20 batches: E1R gained 10.31 pp at 50K, paired 95% CI [10.05, 10.57]. Six batches met the ±2 pp E1 equivalence margin. | Shift MQ reached a +11.44 pp average gain. The largest level-2 bucket grew to 10–16× its mean for E1, versus about 2× after retraining. | Retraining restores recall under this stream's drift in both engines. Effects of similar size coexist with substantial snapshot-specific differences. IDS and OOD are separate descriptive panels. |
| Publication timing under Shift | In the independent validation replay, aligning topology reduced the batch-11 gap from 22.50 to 0.21 pp. PG recall changed from 0.6802 to 0.9760 at the same 500,279 live IDs. | The reference had already published the level-3 topology used in the aligned replay. | At that snapshot the publication schedule explains most of the gap. Batch 10's residual and different router fits limit generalization. The replay leaves the frozen MQ result intact. |
| Insert-only versus IVFFlat and HNSW | The accepted 0–5 window reached 325K. At the final snapshot and target 0.90, E1 was 20.705 ms, IVFFlat 14.032 ms, HNSW m4 3.999 ms. Default HNSW returned 0.9113 at ef = 30 in 1.726 ms, an upper bound at target under the first-point rule. | Insert-only E1R gained 0.54 pp on average over E1. At the matched batch-5 target, Qdrant E1 took 30,315 scores versus 32,664 in PG. | Window 0 shows faster pgvector baselines on its node and similar E1 work across engines at one snapshot. Complete Insert-only streams and a same-node 10.12M comparison are separate gates. |
| Imbalance-triggered retraining | Over batches 0–2 the 8× threshold never fired. Maximum observed eligible imbalance was 2.85×. Mean R@30 at 50K was 92.88% for E1 and the trigger and 94.17% for E1R. | The pinned Shift mechanism motivates the trigger. Qdrant's study did not evaluate this PostgreSQL policy. | These early batches do not test trigger effectiveness after it fires. A full-stream zero-firing outcome would document when this frozen threshold elects E1. |
| Maintenance under load | First accepted same-node pair: unlocked writer service p99 5.413 s, locked 5.208 s. Unlocking completed 25 versus 59 publications, with peak backlog 56K versus 6K and 75 discarded fits. | The pinned concurrency report on a 16-dimensional exhaustive fixture documented a busy fraction of 2–14.9% and concurrent rebuild behavior. | Both integrations expose concurrency as a systems concern. The workloads, publication semantics and metrics differ. The PG counterbalanced pairs test whether the observed backlog and tail behavior persist across order and host. |
| Filtered search | The sealed 60K fixture gave 100% recall for exact search at 0.1% and 1%, scoring 60 and 600 qualifying vectors. Iteration returned all 30 at 10% and 50%, yet mean recall was only 20.00% and 48.33%. Generic prepared estimates used 20K for every setting. | An exploratory 300K static-LMI payload-index experiment switched to exact at 1% and 0.1% and reached 100% R@10 over 1,000 queries. The MLP routed arm achieved 88.38% at 10% and 92.27% at 50%. | Both support an exact route for very selective predicates. Qdrant enumerates matches from a payload index. PostgreSQL's fixture visits the heap and tests SQL filters. Corpus, predicates, index policies and k differ, so the routed recall figures do not establish an engine ranking. |

## Thesis structure

Use the 10.12M multi-level cost and Shift retraining results in the algorithm
chapter. The matched-topology replay belongs with the evidence that engine
publication schedules matter to snapshot parity. Present the Qdrant and
PostgreSQL integrations in parallel system chapters. The insertion baseline
frontier, concurrent maintenance, and predicate selectivity belong in the
evaluation of engineering trade-offs, with each engine's operational
preconditions and measurement boundaries.

PostgreSQL provenance and gates are in [10.12M results](DLI_10M_QUALITY_RESULTS.md),
[Shift MQ](R3_SHIFT_MQ_RESULTS.md), [topology replay](DLI_SHIFT_TOPOLOGY_REPLAY.md),
and [first windows](R3_FIRST_WINDOW_RESULTS.md). Qdrant research references are
the Emma-path Phase 3 reports on revision
a22fbc0de7c48c6212aca64fccd1476fe4dbd0dd and the concurrency report pinned at
2bbb962b244a0119dc60115e8ee732679b0a8521. The incremental E1 study does not
evaluate Qdrant's later frozen DLI-best policy.

Qdrant filtering evidence comes from the exploratory 300K nprobe-16 result in
the 2026-11-19-lmi-adaptive-filtering archive. Its source was
1b323f496b8dbebf5ac638800a925f53140a5b5f plus the pinned benchmark test.
Result SHA-256 9042bacc48ff27be5c4875a56e2ecda690744e978f3ef544adc8dd1b79912b68.
At 1% and 0.1% Qdrant reported 2,973 and 298 matching points. The archived
result does not expose actual per-query scored-vector work for the routed arm.
