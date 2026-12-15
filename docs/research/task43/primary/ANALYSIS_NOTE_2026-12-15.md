# Analysis admission and output details, 15 December 2026

Written before any analysis of W3–W5-PG, A9-PG or A14.3-PG. The [freeze](FREEZE_2026-12-13.md), grids,
estimators, thresholds and families stand. Part 1 is an author decision taken after seeing that the rows
exist, and must be disclosed. Part 2 only fixes names and readings that the freeze and
[DEC20](../peer-interfaces/DEC20.md) leave open, so that two separate analyzers can be compared.

## 1. Empty S-LMI replies (author decision)

The static driver (`tools/pg_primary_static.py`) never had the nonempty-result gate that stopped ten IVFFlat
windows. It stores `ids = []` when the probed buckets and the delta hold no live row. Before writing such a row it
checks one scan trace, the requested probe count, zero fallbacks, the accounting bounds and a positive time.
A count on 15 December found 409 such rows in 39 of 84 verified S-LMI and S-LMI/4 windows, all at 1, 2 or 4 probes.

**Rule.** For arms `slmi` and `slmi4`, `ids = []` is valid when `index_scored`, `executor_scored`, `delta_scored`
and `scored_total` are all zero, `recall30_g1 = 0`, `k_eff = 30`, the time is positive and the budget is not the
exhaustive one. Keep the query in every denominator with recall 0, zero work and its measured time. A nonempty
reply needs positive work. No rerun, imputation, exclusion or change of grid. This matches the
[IVFFlat rule](IVFFLAT_EMPTY_2026-12-15.md). S-LMI has no separate audit file, and the raw trace text was not
stored: the evidence is the driver's in-run check and the row counters. All other arms keep the strict rule.

This supersedes "Reject every other empty reply" in DEC20 for these two arms only.

## 2. Output details

- **Studies and files:** `w3-w5`, `a9`, `a14.3`. Each is analysed once, when every window it needs is verified.
- **Families:** `W3-W5-A` (5), `W3-W5-B` (30), `A9-A` (14), `A9-B` (56), `A9-C` (70), `D-CLI` (16). Rule A for the two
  DLI-best/E1 families, rule B elsewhere.
- **W3:** batches 0–19, all in the estimator. One row per seed and panel, with the full family size on each.
- **W4 and W5:** batches 1–20, `decision = "descriptive"`, intervals still reported at family size 5 or 30.
- **Replication (W3):** `replicated` is true when both seeds give the same decision and it is one of `supported`,
  `not supported`, `better`, `worse`, `equivalent`. `inconclusive`, `not decidable (upper bound)`,
  `not attained` and descriptive outcomes never replicate.
- **A14.3:** client time, batches 1–20. X is the arm at S = 2 or 4, Y the same arm at S = 1 or HNSW at the same S.
- **Work rows** carry `index_only`, as in DEC16. `exploratory` is true when either side is C-CLI.
- **`baseline`:** batch 0 in `per_arm` form for W4, W5 and A9. Never in a comparison.
- **`diagnostics` per series:** `unattained_batches`, `nonmonotone_batches` (mean total work falls between two
  consecutive grid points), `maintenance_seconds` by batch from the window that owns query 0 and that batch, and
  `index_bytes`, null because it was not logged.
- **`fixed_work` for W4 and W5, batches 1–20:** `mean_W` over attained batches, `recall_50k` as the mean over batches
  whose method is `exact` or `interpolated`, and `methods` as counts. `capped` and `unreachable` stay out of the mean.
- **Unavailable:** E1, DLI-best, S-LMI/4, CLI and C-CLI on AG News and Llama ("metric not supported by the measured
  build"), and Llama W1 HNSW ("incomplete: window b10-20 failed the mutual tie containment gate").
- **Paths:** `$OUT` is the plzen1 directory `lmi-metacentrum/pg-primary-20261214`.
- **Hardware:** cluster from PBS where its history still held the job on 15 December, otherwise null. CPU always from
  the archive. Single-server latency therefore mixes AMD models and is read as such.
- **`panel_sha256`:** SHA-256 of the concatenated hex digests, in batch order, of each evaluated batch's query file as
  pinned in the plan. `gold_sha256`: digest of the raw `oracle.jsonl`.
