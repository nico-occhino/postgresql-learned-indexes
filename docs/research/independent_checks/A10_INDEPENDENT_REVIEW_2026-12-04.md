# A10 independent cross-check, 4 December 2026

## A10.1 agreement

The independent JSON (SHA-256 `769c10822054c96ff51d8c97e4ef254dccd6c508f17bdede3465cfbaaa390af7`) and Qdrant primary JSON (`7c6c48d8c3ff567a36f46d4536bda52e59bbf1ea2182d79d17daa89f7dd2d64a`) contain the same 65 unique keys after mapping exploratory family names. All 65 R values and both 95% interval endpoints agree to a maximum relative difference of 3.69272e-14. All 55 confirmatory decisions agree. Eight independent workload/arm work gates pass; no cells are missing.

The stronger comparison of Bonferroni intervals finds **20 mismatched endpoints**, all in the ten descriptive correlated comparisons; no confirmatory interval mismatch was found. The peer output gives these exploratory intervals level 0.95, equal to its ordinary intervals; the independent output uses the corresponding F-A or F-B family adjustment. Maximum relative discrepancy across all fields is 0.0109606331. These are exploratory intervals and do not change the 55 decisions, but the complete A9.6d-style interval agreement is not established. Do not silently normalize the different interval definitions.

The independently generated comparison and memory-check JSON is retained on MetaCentrum at `a10-20261202/codex-analyzer/a10_independent_review.json`, SHA-256 `86ded6073ea07786134fdebd9d9ed39718fe260ebd3b1ad4db69d4aae444bbdf`. The script is `docs/research/a10_independent/a10_independent_review.py`; set ROOT to the research storage root.

## A10.2 memory table

Qdrant sources were read at commit `ba59eef8b8cfebef721a53d78661b62100d0057b`: results document SHA-256 `563d1a739df96aaa0ef5e8af21bcbd67194299bdc95df48baedcbbe7d0750c52`, preregistration SHA-256 `6e7a659bdab99f16b9b462d25ba5ebbd447be0c68b6ced8d1c39131f6a16229f`.

Nine independent checks compared the printed values with job summary, compare, cgroup-limit and hardware files, verified those files against their SHA256SUMS, and recalculated limits as ceil((B + fF)/MiB). All limits, peak RSS, cold and warm latency, warm major faults/query, and recall agree to displayed precision. Every job's comparison reports 3,000 checked, zero mismatches; all three passes have 1,000 queries and the stated recall. Result by row:

| Arm | f | Job | Table, limit and consistency |
|---|---:|---:|---|
| DLI-best | 1 | 26258558 | Match |
| DLI-best | 0.5 | 26258559 | Match |
| DLI-best | 0.25 | 26258560 | Match |
| HNSW | 1 | 26258561 | Match |
| HNSW | 0.5 | 26258562 | Match |
| HNSW | 0.25 | 26258563 | Match |
| S-LMI4 | 1 | 26260666 | Match |
| S-LMI4 | 0.5 | 26260667 | Match |
| S-LMI4 | 0.25 | 26260668 | Match |

For S-LMI4, the archived process peak (VmHWM) is 1,084.57 MiB versus the 1,081 MiB cgroup limit at f=0.5 and 707.20 versus 691 MiB at f=0.25. Independent GNU time peaks are also above the limits (1,083.56 and 706.48 MiB respectively). Source `lib/collection/src/tests/lmi_lifecycle/dli_selection_frontier.rs` lines 913–922 (SHA-256 `95adae0db00509adcc1e8ac1637a342e8ce6589e70a4d11079601e767391b284`) confirms the reported measure reads process `VmHWM`; the summary tool copies that value (SHA-256 `423e4b73509f653b75a51b1f967b1b340d571043ef4757e050d6a70145de32dc`). Process resident high-water and cgroup-charged usage are different accounting quantities; shared file-backed pages are a plausible explanation, not a demonstrated cause here. The archived limit and process maxima do not contain the contemporaneous cgroup charge, page ownership, or per-page accounting needed to prove the mechanism or prove a limit breach. No new jobs were run.
