# A10.3 PostgreSQL-side independent check: submission readiness

Status: **own analysis finalized and sealed; peer comparison not yet opened**. This section was recorded before opening the Qdrant A10.3 output.

## Frozen inputs and stage

- Input list: Qdrant `research/dli/final_benchmark/a10/a10_3_inputs.json` at `54b9379465b795507ad15b9d774294f553512894`, SHA-256 `fa2f5e2a7031851d04ad09cd860db62ff8493769fa6069e38d3f94755cb41484`.
- Plan: `final-benchmark-20261126/plans/W1-20261201/plan.json`, SHA-256 `b152106545873b531529d951847a6a6b85cda5afa8148c2f8e2fdfbe0a5d34a6`.
- Independent checker and estimator: PostgreSQL commit `7ae7f4065e830f1cc0adf871ddbbabb611502417`, included in the pushed branch at `36639baf40122b4e686ed7fd19c32180edf6111b`. The remote branch SHA was verified independently after the push.
- The earlier provisional stage was **not submitted**. The submitted stage is `$ROOT/a10-20261202/codex-analyzer/a10-3-independent-36639ba/`; its `source_commit.txt` names the pushed commit and `inputs.sha256` has SHA-256 `43107a4d21061a97f67dfa43ac92c74cc163887d3b1089878d9e40eb672c2f26`. All five staged inputs passed `sha256sum -c` on the submission host. The frozen plan hash also matched.
- Script: `docs/research/a10_3_independent/ANALYZE.pbs`, SHA-256 `4b845d10106789e2e9f7b6481b04c93ce1e59f53416303a25efcf1decb427f83`. It was submitted from the stage directory with `IN`, `OUT_ROOT` and `LMI_ROOT` set to the checked paths. Job `26326767.pbs-m1.metacentrum.cz` finished with PBS exit 0 in 00:06:07, using one node with 8 CPUs and a 96 GB request. The archive is `$ROOT/a10-20261202/codex-analyzer/a10-3-independent-26326767.pbs-m1.metacentrum.cz/`.

## Independent output sealed before peer comparison — 6 December 2026

`sha256sum -c SHA256SUMS` passed for all five archived files. `admission.json` says `pass=true`, admits **19/19** runs and checked **798** row files. The PBS record gives final exit status 0. Own-output SHA-256: `admission.json` = `7745b66a7ac1ae1ed6c660f229e9fdef4e73de89e6d4c789f52c7ddf74e5b9fe`; `independent_analysis.json` = `224fffdf008019bac4740d1e4cd04a8d17e41348c0656ffa48a9cff6454f3f91`; `SHA256SUMS` = `99bacf6b9a4717c6a2055bc8701fdd1ca3974a47263eabab7fb8c1a5a5c301c3`. The peer result has **not** been opened while recording this evidence. Agreement is still untested.

## Admission before analysis

`admit.py` checks the pinned input and plan hashes; the 19-run design and disjoint 1,000-query coverage; the admitted gate and completion marker; SHA-256 of every consumed ledger and row file; all 21 batch live counts and hashes against the plan; complete work and timed grids; and one exact G1 known answer per assigned query and batch. It records the post-checksum completion-marker hash separately. A persist-phase cleanup failure is accepted only with the declared marker and already complete, independently checked evidence. Any failure stops before the estimator runs.

The PBS script then runs the frozen 18-row Family D schedule with 10,000 resamples and seed 20261204. It seals `admission.json` and `independent_analysis.json` before any peer output is opened. The comparison with the peer will check every R, 95% and Bonferroni interval endpoint, decision, attained batch and per-batch X/Y value at 1e-9 relative. No outcome is claimed yet.

## Comparison attempt 1 — 6 December 2026

After the own-output hash commit `5e7665902b54887667b4ddedae42fa6256fd4d90`, the peer `A10_3.json` matched its pinned SHA-256 `5bb7f74d08f43e8fb36a1a2904e5b765260e55a06800f2df0c871620fa38ab63`. The first comparator at `b80ad3be6ee45112eb62164103c90e5340410d8d` produced JSON SHA-256 `ee3f2cd1413893a9293e1c0b3e1ab1bed20815265190e21321a6a38fbbff5a7a` and returned **DISAGREE**: 24 optional-schema differences (`status` exists only in the peer output; `upper_bound_batches` exists only in the independent output). Its 552 common numeric checks had maximum relative difference `3.154092136800913e-14`; the six `not run` rows matched. This was an overbroad comparison schema, not an estimator change. The A10.3 agreement request names R, both intervals, decision, attained batches, resamples not reached and per-batch X/Y; it does not require either optional field. The comparator is being narrowed to exactly those shared registered fields. Both original analysis files and their hashes remain unchanged. A second comparison result will be recorded separately.

## Comparison attempt 2 — AGREE

Comparator commit `225f8783bf552f56f27fbbcf86b5c87d150bd2cf` excludes only the two unshared optional fields identified above. It used the **same frozen analysis files**, verified both SHA-256 values before reading, and ran on MetaCentrum. Derived comparison JSON SHA-256 is `c6ebcc40104a86c6a63a0097eceb21baf2d2f584a7a313f96e485c1954eb06fe`. All **18/18** Family D rows matched, including six `not run` S=8 rows. The 12 run rows matched on R, both confidence intervals, decisions, attained batches, resamples not reached and every per-batch X/Y value. Across 552 common numeric checks, the largest relative difference was `3.154092136800913e-14`, below the registered `1e-9` threshold. There were **zero mismatches**. Verdict: **AGREE**. This agreement does not make PostgreSQL's own D-PG study complete; it cross-checks Qdrant A10.3 only.

Nine offline tests passed, including synthetic archive admission, checksum tampering, known-answer rejection, exact C1 boundary and fixed Family D row count. `bash -n` and `git diff --check` passed.

## F-PG critical-path assessment

The five-row candidate census and four-arm 2K SQL integration gate have passed. The existing 100K wrapper deliberately fails because `run_filter_100k.py` does not exist. Trained DLI-best publication, full shared-plan W1/W2 replay, filtered G1 ingestion, exact PostgreSQL oracle, named scan/counter checks, archive validator and runtime projection are still required. Based on these concrete missing interfaces, implementation and local verification are estimated at **4–6 engineering days**, before a measured 100K segment and stage review. This is a planning estimate, not a measured runtime. The desired 15 December primary start is at risk; no 100K filtered rows have been read.

Next safe step: implement and test the trained E1/DLI-best publication path in a disposable local cluster, then integrate the remaining arms and plan files. The 100K rehearsal remains separately author-authorized.
