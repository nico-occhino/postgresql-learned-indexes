# Independent A9 results review — 2 December 2026

Reviewed Qdrant RESULTS_A9_CROSS_DATASET.md at 882bca038f2dd2917c88df7456c092fb21458108 (SHA-256 e24d3063752f01b18da6535d64e2b5ab0aecb0202835d7abd801a78b6eecc545) against the independent A9.6e output SHA-256 01a0c945a09e95c24cecc752365ac8e7df6c642be3a337d36c9520387865a93d. The preregistration SHA-256 is a057add53534735015295640d58baba830d0c40f682efdcba0c42ee408522ac8. The rerun followed sight of the peer output.

| Location | Claim | Independent evidence | Verdict |
|---|---|---|---|
| Appendix A | R, both intervals, decisions, bounds, attainment and rejected draws | 150 of 150 rows checked; no field mismatches. | Match. |
| §1 | Family A supported 6/14, 0/2 sensitivities | 6/14 and 0/2; W1 2/7, W2 4/7. | Match. |
| §2 | Family B counts better/worse/upper bound/descriptive/unindexed/A7.5 | 9/27/8/6/4/2. | Match. |
| §3 | Family C comparison counts and ranges | All seven count rows match; C-CLI/DLI-best 0.119870–0.518683; C-CLI/CLI 0.222427–0.668060. | Match. |
| §3 | C-CLI is the cheapest learned index on every cosine dataset | C-CLI beats CLI and DLI-best in 10/10 cells each; versus S-LMI/4, 6 better, 3 not decidable, 1 incomplete. | Overbroad: restrict to the two named comparators. |
| §§1–2 | f16-query sensitivity | Decisions unchanged; work differences <0.0001; S-LMI/4 latency changes match displayed values. | Match. |
| §5 and Appendix PU notes | Plain-tail fractions | Independent estimator contains no plain-tail values. | Not independently verifiable from the requested output; separate topology evidence is needed. |
| §0 | Jobs, gates and retry history | Job provenance and gate receipts are not estimator fields. | Not established by this output. |

The documented ordinary 95% decision intervals, fixed Bonferroni family sizes 14/56/70, A2 bounds, A7.5 descriptive-only treatment, and no-pooling limitations agree with the pinned preregistration. No other discrepancy was identified in the checked estimator fields. The compact audit JSON and script accompany this review; raw results remain on MetaCentrum.

## Plain-tail independent topology addendum — 2 December

Using the frozen input-list SHA-256 78acc0832519d8cc5672d90495d71ae5a8f2dcfdc9c5c9cabbb523b64984ba8c, the independent script read segment live counts and types from all 32 archived static-arm runs. S-LMI/4 uses batches.jsonl and treats null learned_buckets as plain; HNSW uses each topology.json and index=plain. It recomputed plain/live for 639 eligible batches (landmark W1 S-LMI/4 batch 20 excluded). All live and plain counts and all fractions agree with Qdrant's a9_plain_tail.json to 1e-6; **zero mismatches**. This verifies the source fractions for §5 and the Appendix PU annotations; the rounded display and means must still be checked separately. No benchmark was rerun and no raw run data were copied locally.

## Display audit — 2 December

At Qdrant commit e923db611, document SHA-256 6bbcecab4d38d8caa25db05a6992b17f456eba79ab1e2896a9e6d236133f578c, the independently recomputed topology fractions reproduce all eight §5 rows (160 rounded batch values and eight means) and all 24 Appendix PU mean/max annotations. **No mismatches.** The reference topology summary SHA-256 is 3797e9c5aa1d6e04177e385a66989d10b6008b3170bf0235874f4621b9e1266e; use the full pin in the audit output or recompute it before citing.
