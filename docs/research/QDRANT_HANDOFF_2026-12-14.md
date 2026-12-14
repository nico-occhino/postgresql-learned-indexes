# PostgreSQL journal and compendium handoff, 14 December 2026

## Development journal entry

### 13–14 December: PostgreSQL primary campaign

- **13 December.** Freeze `84563d1` covered W3–W5, A14.3 and A9 on build 26336463.
  A9 includes five cosine datasets plus descriptive native HNSW runs for AG News and Llama.
  Dispatch began under a 100-node cap.
- **First 23 gates.** Eighteen passed. Three IVFFlat builds failed before queries because
  W3 needed 2,942 MB and W4 and W5 needed 4,993 MB each against a 2 GB limit. A14.3 CLI at S = 1
  and A9 AG News HNSW hit walltime.
- **14 December.** Amendment `fb7d604` raised IVFFlat build memory to 8 GB with a reset
  check before queries. Elapsed times justified shorter windows for A9 HNSW and A14.3 CLI
  and C-CLI. C-CLI passed feasibility. Grids, families and gates stayed fixed.
  With 100 windows outstanding, the author raised the cap to 106 nodes for six gates.
  All three IVFFlat replacements and both shorter gates passed. The A14.3 C-CLI primary
  gate was queued at 14:45 UTC.
- **Crash recovery.** All 160 learned-arm and 32 HNSW attempts passed recovery checks.
  None of eight C-CLI attempts reached publication. The independent recount
  agreed on all 24 applicable cells. Of 192 attempts, 172 proved interruption. The reviewer
  knew the pass totals before recounting the classes.
- **Memory and cleanup.** M-PG counted leaked and reusable pages in the cap, giving E1
  and DLI-best more room per used byte. F-PG W2 omitted batch VACUUM on both controls.
  The matched-cleanup sensitivity and A12-PG await independent agreement.

## Compendium rows

| Study | Record | Source |
|---|---|---|
| A15-PG | Independent recount agreed. C-CLI publication untested. | [Trial record](engineering/A15_PG_RESULTS.md) |
| M-PG | Released caps include unread pages. Used-footprint check pending. | [Census](task43/mpg/MPG_PAGE_LEAK_LIMITATION_2026-12-13.md) |
| F-PG W2 | Released rows unchanged. Matched cleanup awaits agreement. | [Limitation](task43/fpg/FPG_CONTROL_VACUUM_LIMITATION_2026-12-13.md) |
| A12-PG | Harness proxy labelled separately. Agreement pending. | [Freeze](task43/A12_PG_FREEZE_CANDIDATE.md) |
| W3–W5, A9, A14.3 | In execution under approval-v2. | [Dispatch log](task43/TASK43_FEASIBILITY_MANIFEST.md) |
