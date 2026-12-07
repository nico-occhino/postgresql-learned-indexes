# F-PG 100K rehearsal verdict, 7 December 2026 (validation panels only)

Status: **engineering verdict before the F-PG freeze; no test row was read.** Jobs 26347802–26347842 (stage
`fpg-rehearsal-f5fee10`), CLI/C-CLI 26348570–79 and the correlated reruns 26348580–81 (stage `fpg-rehearsal-de3117d`).
Computed on MetaCentrum by `fpg_rehearsal_verdict.py` (output `fpg-rehearsal-verdict.json` there); only these
aggregates came back.

## Integrity

- 46 completed jobs; **every job's SHA256SUMS verified**. Longest job 4.97 h (24 h rule kept).
- Stops under the pre-amendment rule (coverage on correlated sets): 26347808, 26347816 (val_cor_0.1, rerun and
  complete), 26347809, 26347817, 26347832, 26347833 (val_cor_0.01 / IVFFlat correlated; rerun as 26364099–101,
  pending). No job stopped on an independent set: **every exhaustive arm passed its coverage gate on every
  independent set, every batch.**

## Grid bracketing of mean G1 recall 0.90 (per batch, 21 batches)

| Arms | Independent sets | Correlated sets (descriptive) |
|---|---|---|
| E1, DLI-best, CLI, C-CLI | bracketed in **every** batch of every set, W1 and W2 | val_cor_0.01 bracketed; val_cor_0.1: 12 of 21 batches, 9 not reached (cap misses: 214 of 1,344 queries) |
| HNSW | **never bracketed**: the lowest knob (ef 30) already reaches 0.90 in every batch | val_cor_0.01: lowest knob; val_cor_0.1: 2 bracketed, 9 lowest knob, 10 not reached |
| IVFFlat | bracketed for s >= 0.1 (W2 s = 1: 20 of 21); lowest knob already reaches 0.90 at s = 0.003 (W1, 21 of 21), s = 0.01 (W1 4, W2 21), s = 0.03 (W1 1, W2 5) | pending reruns |

**Cause (measured, W1 batch 20).** Under the fixed cap L with the approved relaxed iterative scans, the index scan
continues until it has emitted L candidates. For HNSW every `ef_search` in the grid is <= 1,000 <= L, so `ef` has no
effect: at s = 1 every ef from 30 to 1,000 gives recall 1.0000 with 9,117–12,221 scored vectors and 1,000 raw
candidates; at s = 0.01 (L = 12,000) recall 0.9990 and about 51,700 scored at every ef. For IVFFlat at small s the cap is
large (s = 0.003: L = 40,000 of 100,000 live), so even 1 probe iterates to L (recall 0.9073 at probes 1, 40,662 scored).
For the DLI arms the budget controls index work separately from L (DLI-best at s = 1: recall 0.6724 at budget 1,000
rising to 1.0 at 56,000; scored 2,721 to 100,000), which is why they bracket.

The approved grid amendment requires a dated amendment before any test row when a grid does not bracket.

## Cost of the 1M primary (projection, not a measurement)

Measured at batch 20 (100K live): mean time per request 55–135 ms; time per scored vector 1.35 µs (DLI-best),
1.49 (E1), 1.43 (IVFFlat), 1.95 (CLI), 2.73 (C-CLI), 4.09 (HNSW). The rehearsal used 59.9 node-hours in all. The 1M
primary uses 1,000 test queries (15.6x) and about 2.7x the scored work per request averaged over W1's growth, so it
projects to roughly **2,400 node-hours** (before prefix replay in split windows); each (arm, set) needs about
40–130 h, i.e. 2–6 windows of <= 24 h. (Batch windows were added to the runner the same day, commit `6f70afa`.)
The 1M filtered plans exist (`a10-20261202/plans/W1`, `W2`: payloads and all test sets). The W2 plan keeps 100,000
live points throughout, so this projection overstates W2, which scales from the rehearsal by the query count only.

## Proposed 1M timing run (before the freeze; validation only)

The projection above rests on assumptions about how scan and oracle costs scale from 100K to 1M; depending on them
the total is about 2,000 to 9,000 node-hours, too wide to size the 24 h windows. The 1M filtered plans carry only the
unfiltered validation set `val`; under the shared payload `r < 10,000` matches every row, so `val` is exactly the
s = 1 condition. The timing run (`SETS=val` in `task43_filter_primary.pbs`, `timing_1m` in the driver) replays the
1M W1 stream for one arm and evaluates the 64 validation queries at every batch with the primary's execution rules
(plan audit on the first query, no raw-coverage audit, exhaustive known-answer gate). It measures per-batch
maintenance at 1M and the time per scored vector at every live size; small-s cells are then scaled by the measured
100K cost ratios between selectivities. W2 keeps 100,000 live points at 1M, so the rehearsal already measures it.
Locally (100K plan presented as 1M): only `val` read, cap 1,000, plan audits on query 0 only, exhaustive gate passed.
