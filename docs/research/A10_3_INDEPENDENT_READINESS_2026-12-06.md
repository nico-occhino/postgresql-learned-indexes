# A10.3 PostgreSQL-side independent check: submission readiness

Status: **provisional stage prepared; job not submitted**. Author approval is required for the push and for this job. The peer A10.3 analysis output has not been opened.

## Frozen inputs and stage

- Input list: Qdrant `research/dli/final_benchmark/a10/a10_3_inputs.json` at `54b9379465b795507ad15b9d774294f553512894`, SHA-256 `fa2f5e2a7031851d04ad09cd860db62ff8493769fa6069e38d3f94755cb41484`.
- Plan: `final-benchmark-20261126/plans/W1-20261201/plan.json`, SHA-256 `b152106545873b531529d951847a6a6b85cda5afa8148c2f8e2fdfbe0a5d34a6`.
- Independent checker and estimator: local PostgreSQL commit `7ae7f4065e830f1cc0adf871ddbbabb611502417` (not pushed at preparation time).
- Provisional stage: `$ROOT/a10-20261202/codex-analyzer/a10-3-independent-7ae7f40-provisional/`; `inputs.sha256` SHA-256 `be4689d6faf210390fa9b2fe3b888a1f504851681aed1468647e6339623743ed`. All four staged inputs passed `sha256sum -c`. The stage is non-submittable until it is reconciled with a pushed commit.
- Script: `docs/research/a10_3_independent/ANALYZE.pbs`. Request: one node, 8 CPUs, 96 GB, 24 h. Submit only from the stage directory, with `IN` set to that directory, `OUT_ROOT` to a new derived-output parent, and `LMI_ROOT` to `$ROOT`. No PBS job ID exists yet.

## Admission before analysis

`admit.py` checks the pinned input and plan hashes; the 19-run design and disjoint 1,000-query coverage; the admitted gate and completion marker; SHA-256 of every consumed ledger and row file; all 21 batch live counts and hashes against the plan; complete work and timed grids; and one exact G1 known answer per assigned query and batch. It records the post-checksum completion-marker hash separately. A persist-phase cleanup failure is accepted only with the declared marker and already complete, independently checked evidence. Any failure stops before the estimator runs.

The PBS script then runs the frozen 18-row Family D schedule with 10,000 resamples and seed 20261204. It seals `admission.json` and `independent_analysis.json` before any peer output is opened. The comparison with the peer will check every R, 95% and Bonferroni interval endpoint, decision, attained batch and per-batch X/Y value at 1e-9 relative. No outcome is claimed yet.

Nine offline tests passed, including synthetic archive admission, checksum tampering, known-answer rejection, exact C1 boundary and fixed Family D row count. `bash -n` and `git diff --check` passed.

## F-PG critical-path assessment

The five-row candidate census and four-arm 2K SQL integration gate have passed. The existing 100K wrapper deliberately fails because `run_filter_100k.py` does not exist. Trained DLI-best publication, full shared-plan W1/W2 replay, filtered G1 ingestion, exact PostgreSQL oracle, named scan/counter checks, archive validator and runtime projection are still required. Based on these concrete missing interfaces, implementation and local verification are estimated at **4–6 engineering days**, before a measured 100K segment and stage review. This is a planning estimate, not a measured runtime. The desired 15 December primary start is at risk; no 100K filtered rows have been read.

Next safe step: implement and test the trained E1/DLI-best publication path in a disposable local cluster, then integrate the remaining arms and plan files. The 100K rehearsal remains separately author-authorized.
