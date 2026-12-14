# Primary amendment, 14 December 2026: IVFFlat build memory, measured re-plan, C-CLI admission

**Author-approved on 14 December 2026, before any affected data.** Execution only: no grid, gate, family, estimator,
panel or plan stream changes; build 26336463 unchanged. Every input to these decisions is job timing or a build
error, never a query result.

## What happened (gate windows, 13–14 December)
- **IVFFlat, W3/W4/W5 (26505579–81): failed** at `CREATE INDEX` of the 10,000-list index at 1M, before any query:
  `ProgramLimitExceeded('memory required is 4993 MB, maintenance_work_mem is 2048 MB')`. The frozen 2 GiB build-only
  setting came from the small synthetic rehearsal.
- **A14.3 CLI S=1 gate (26505570): cut** at its 4 h walltime at batch 19 of 20 (planned 2.25 h; about 4.3 h needed).
- **A9 HNSW gate, AG News 1024-d (26505577): cut** at its 3 h walltime at batch 16 of 21 (planned 1.87 h; about
  4.0 h needed).
- **A14.3 C-CLI feasibility gate (26500727): passed** (adan, AMD EPYC 9554).

## Changes
1. **IVFFlat build memory:** `maintenance_work_mem` for `CREATE INDEX` of the IVFFlat index raised from 2 GB to
   **8 GB** (jobs have 96 GB), still scoped to the build transaction and checked reset before any query
   (`task43_dpg.py`, config `ivf_build_mem`). The three failed IVFFlat gates are resubmitted unchanged otherwise, as
   recorded replacements (approval `resume`, attempt 2).
2. **Measured re-plan** (`tools/pg_primary_plan.py`, `GROUP_FACTOR`): query-time factor **2.2** for A14.3 CLI and
   C-CLI (CLI gate ×1.9 measured, rounded up; C-CLI uses the same model) and **2.5** for A9 HNSW (×2.1 measured on
   AG News, rounded up). Only these three groups are re-windowed (more, shorter windows, each ≤ 12 h planned and
   ×1.5 ≤ 22 h requested); **every other window keeps its id and parameters**. Plan `windows.json` v2: 650 windows,
   about 7,467 node-h (v1 `windows-v1.json`: 588 windows, about 6,224 node-h). The two cut gates' ids are
   **superseded** (kept in the ledger as evidence, not resubmitted); the re-planned groups have new gate windows.
3. **A14.3 C-CLI admitted** (its feasibility gate passed).
4. **Dispatcher** (`tools/pg_primary_dispatch.py`): approval-named failed windows can be resubmitted like cut ones;
   approval-listed superseded ids are skipped when loading the ledger.

Stage, approval-v2 and its pin are recorded in `TASK43_FEASIBILITY_MANIFEST.md`.
