# For the Qdrant session: development journal entry and compendium rows (12 December 2026)

The PostgreSQL side cannot write the Qdrant repository. This file holds the text for the Qdrant session to copy into
`research/DEVELOPMENT_JOURNAL.md` and to rebuild `research/compendium/` from. Sources: this repository at the commit
that adds this file; every number is copied from the cited released document, which governs.

## Development journal entry (paste under 12 December 2026)

**PostgreSQL Task 4.3 released; A16-PG complete; A15-PG at 1M.**
- **F-PG released (11 Dec; 2A, 91 comparisons).** DLI-best needs less total work than E1 in 11/11 filter cells
  (R 0.735–0.872 W1, 0.635–0.860 W2, all supported); against HNSW worse wherever decidable on W1 (1.43–2.69), W2 not
  decidable (A2); against IVFFlat better in 13/22 (all W2 rows); C-CLI better than DLI-best in 11/11 (0.310–0.701),
  CLI in 6/11. The 9 descriptive correlated rows were added under a dated note and agreed. Limitation: 25 of 26
  E1/DLI-best cells pool more than one training realisation.
- **D-PG (9 and 11 Dec).** Work cells agreed: DLI-best ×2.183 (S = 2), ×2.555 (S = 4). Confirmatory latency cells come
  from the original runs with the cross-cluster stall as a stated limitation (preregistered fallback). The agreed
  descriptive single-cluster rerun: DLI-best latency ×1.166 / ×1.207, DLI-best/HNSW 5.605 / 4.588.
- **M-PG released (9 Dec; 2A, 859 values).** Answers unchanged under every cap; p50 at ¼ F: DLI-best ×1.85,
  E1 ×2.39, IVFFlat ×9.64, HNSW ×14.2, C-CLI ×7.62, CLI ×16.7.
- **A16-PG complete (12 Dec; E, 10/10).** Streaming replicas under `wal_consistency_checking = 'all'` replayed the
  1M W1 plan with 0 inconsistencies, 1,000/1,000 identical answers and identical index pages for E1, DLI-best, CLI,
  C-CLI, HNSW; PITR to the LSN after batch 10 exact for all five. A logical dump loses the learned state: DLI rebuilt
  untrained, CLI and C-CLI indexes not restored.
- **A15-PG (in progress; E).** After a driver bug in the completion step (the W2 plan deletes ~31% of a batch's own
  inserts; reproduced and fixed locally; recorded reruns 26476056–65): E1 and DLI-best 80/80 trials passed, kills
  proven mid-statement at insert, delete, VACUUM, publication and checkpoint; CLI, C-CLI, HNSW running.
- **Training nondeterminism (diagnosis, 10 Dec).** DLI router training is not bit-reproducible across CPU generations
  (torch kernel paths); on the same Zen generation D-PG work reproduced exactly.

## Compendium rows (section "engines": Qdrant and PostgreSQL side by side)

| Pair | PostgreSQL | Source (this repository) | State |
|---|---|---|---|
| F-PG ↔ A10.1 / A14.4 | DLI-best/E1 R 0.735–0.872 (W1), 0.635–0.860 (W2), 11/11 supported; DLI-best/HNSW W1 worse where decidable (1.43–2.69), W2 not decidable; C-CLI/DLI-best 0.310–0.701 | `docs/research/task43/fpg/FPG_RESULTS.md` | released 11 Dec, 2A |
| M-PG ↔ A10.2 / A14.2 | warm p50 at f = 1 / ½ / ¼ (ms): DLI-best 27.465 / 27.512 / 50.715; HNSW 2.623 / 13.026 / 37.171; CLI 77.256 / 828.421 / 1,287.817; C-CLI 64.336 / 331.866 / 490.198 | `docs/research/task43/mpg/MPG_RESULTS.md` | released 9 Dec, 2A |
| D-PG ↔ A10.3 | work R: DLI-best 2.183 (S = 2), 2.555 (S = 4); latency, single-cluster rerun (descriptive): 1.166, 1.207; DLI-best/HNSW 5.605, 4.588 | `docs/research/task43/dpg/DPG_RESULTS.md` | work and confirmatory latency released 9/11 Dec (2A); rerun agreed (D) |
| A16-PG ↔ A16 | 10/10 passed: replicas 0 inconsistencies, identical answers and pages; PITR exact; logical dump loses learned state | `docs/research/engineering/A16_PG_RESULTS.md` | complete 12 Dec (E) |
| A15-PG ↔ A15 | E1 and DLI-best 80/80 trials passed at 1M; CLI, C-CLI, HNSW running | `docs/research/engineering/A15_PG_RESULTS.md` | in progress (E) |

Definitions that differ (state with every row): B (PostgreSQL: peak anonymous + shared at 1M; Qdrant: process base at
100K), storage (PostgreSQL `read()` into shared buffers; Qdrant memory maps), estimator for the Qdrant sharding ratios
(derived from means), and recovery mechanism (PostgreSQL WAL replay and PITR; Qdrant snapshots and shard transfer).
