# Drained-buffer page leak: re-measurement proposal — 7 December 2026

**Status: proposal for the author; no job submitted.** It needs the author's go for one build job and one 10M job.

## What is known
- **The leak** ([audit, 22 Nov](AUDIT_2026-11-22.md) §2): every publication creates a new mutable buffer, and only
  sealed posting pages were retired into the reuse pool, so superseded buffer pages (and stale hierarchy, directory and
  model pages) stay allocated but unreachable. It wastes space; no reachable or learned page is lost.
- **The only 10M count** (before the fix): `unclassified_unreachable_pages` = **2,039,405** of 4,905,252 pages
  (jobs 25828450 and 25840511, `native/dli/experiments/verified_temporal_full10m_reclamation.json`).
- **The fix** is three commits on the engineering branches `engineering/dli-best-20261127` (75b2318) and
  `engineering/dli-planner-20261124`: `b658474` (recycle committed drained-buffer posting chains, opt-in
  `recycle_drained_buffer=true`), `c97983c` (recycle retired buffer anchors with typed grants) and `9400b52` (retire
  obsolete generation metadata). Its local paired measurement on that branch (`DLI_DRAINED_BUFFER_REUSE.md` there):
  11,033 unclassified pages with sealed-only reuse against 33 with drained-buffer reuse.
- **The research branch does not contain the fix.** It diverged from those branches at `25ced35`; the sealed Task 4.3
  runtime (26336463) is built from the research branch, so every Task 4.3 job runs without it.

## Census tool, local test (7 December 2026)
`tools/classify_dli_pages.py` classifies every page of a checkpointed temporal DLI index by its header and reconciles
`dli_research.temporal_page_census`. Local test on the sealed runtime 26336463 (research build, no fix): a synthetic
60,000-row insert-only stream in 12 batches of 5,000 (`make_dpg_main_fixture.py --rows 60000 --batch 5000`, DLI-best
through `run_distributed.py`, every gate passed), census at generation 13: 33,239 pages, unclassified unreachable
**11,082 = 11,011 superseded buffer pages + 71 stale hierarchy, directory and model pages**, learned posting pages not
active, reusable or pending: **0**. The tool reconciles the census exactly, and the leak is present in the build that
Task 4.3 uses.

## Proposal
1. **Build (separate, not on the research branch):** the DLI extension from `engineering/dli-best-20261127` (75b2318)
   with the same toolchain as the earlier 10M runs, as its own runtime archive. Merging the fix into the research
   branch would change the binary under the running Task 4.3 jobs and require the rollback, crash and fault-injection
   suites to be rerun first; it is not proposed now.
   One job: 8 CPUs, 32 GB, 1 h.
2. **10M re-measurement:** the 10.12M temporal ingestion of 25840511 (same corpus `f5868d6e…16e5`, same driver,
   5,000-row publications, 2,024 publications) with `recycle_postings=true, recycle_drained_buffer=true`; at the end
   `CHECKPOINT`, `temporal_page_census` and `classify_dli_pages.py`. **Gate (audit §2):** unclassified unreachable
   pages = the protected build-time fallback only. Reported beside 2,039,405, with the final file size.
   One job: 8 CPUs, **96 GB**, 400 GB SSD scratch, 24 h. The earlier runs requested 192 GB, but their 125 GB cgroup
   peak was mostly page cache; anonymous memory was about 31 GB (backend 13 GB, client 18 GB). If the job is killed
   for memory, that is recorded and brought back to the author; it is not resubmitted with more memory silently.
3. **What it can claim:** the fix's effect on the space leak at 10M on the engineering-branch code. It does not change
   any Task 4.3 binary or result; the thesis states that the Task 4.3 runs use the build without the fix.
