# Static experiment gap decision

**Decision date:** 2026-11-20
**Scope:** additional static learned-index experiments, after audit of the accepted Qdrant and PostgreSQL evidence.

## Decision

**Freeze the existing static studies; do not rerun the 10M Qdrant or PostgreSQL campaigns now.** The accepted PostgreSQL full halfvec run is complete and has exact SQL ground truth over all 10,120,191 stored vectors, independent Float64 rescoring, named-plan checks, 26 configurations, validation/test separation, model-cache on/off, and immutable raw artifacts. The accepted Qdrant full query archive supplies an official-gold paired query panel large enough to reconcile most exact top-10 sets offline. A rerun would consume substantial resources but would not resolve the most important remaining gaps without first settling model/data identity and the measurement boundary.

This decision is limited to static experiments. It is **not** a claim that Qdrant and PostgreSQL are fully matched or that the native LMI is superior. It permits the next DLI engineering stage while preserving the static limitations below.

## Evidence supporting freeze

- PostgreSQL PBS run `25751324.pbs-m1.metacentrum.cz` passed the full-run validator and retained per-query results, exact/ANN plans, index build/resource records and artifact checksums. It used 10,120,191 halfvec vectors; the imported router is 768→512→3162. The accepted report and manifest are already tracked.
- Qdrant `queries.full.jsonl` includes the same source query rows (1000–1039 and 2000–2079), official top-10 gold IDs, LMI top-10 IDs, candidate counts and HTTP timing. Offline analysis covered 120 rows without rerunning either engine.
- PostgreSQL exact top-10 agrees with official gold on 116/120 shared rows; the held-out cohort has 77/80 complete set matches, with mean overlap 0.99625. PostgreSQL's separate exhaustive Float64 oracle and SQL tie diagnosis are documented in the accepted run report.
- The PostgreSQL selective and exhaustive settings, plan evidence and quality/cost frontiers already answer the within-PostgreSQL static question. The archived run includes pgvector IVFFlat and HNSW as independent baselines; no algorithm change or retuning is warranted here.

## Remaining gaps and disposition

| Gap | Why it matters | Decision |
|---|---|---|
| Qdrant evaluated-segment router SHA differs from the PostgreSQL pin's Qdrant-router SHA | Prevents a verified same-weight claim. Hashes may represent different file encodings, but that mapping is not yet proven. | Keep cross-engine recall as shared-query, same-family evidence with a prominent caveat. A bounded artifact/weight/logit identity audit is justified only before a same-model thesis claim, not before DLI implementation. |
| Qdrant versus PostgreSQL stored vector bits and normalization-before-rounding | Both say Float16/halfvec and cosine, but Qdrant's `cosine_normalized` preprocessing and pgvector's raw stored halfvec cosine path can differ near ranking boundaries. | Keep official Qdrant gold and PostgreSQL exact SQL as separate references. Do not normalize/rewrite an accepted dataset or redefine truth. A deterministic 4-query bit-and-score audit may be done if exact cross-engine numerical attribution is needed. |
| 4 of 120 exact SQL top-10 sets differ from official Qdrant gold | Quantifies representation/reference mismatch; current cross-summary lacks PG scores for every returned Qdrant ID, so it cannot attribute the cause. | Report the IDs/overlap and preserve both references. Do not call all differences ties or assign score deficits without per-ID scores. |
| Unmatched Qdrant HTTP and PostgreSQL SQL timer, cache state, hardware and concurrency | Makes an engine speed ratio scientifically invalid. | No rerun until a shared runner, host, cache and timer boundary are preregistered. Use within-engine comparisons for performance claims. |
| Different search effort (Qdrant nprobe=4; PostgreSQL sweeps 16–3162) | Result recall and work are not a matched-recall/matched-work comparison. | Do not infer which learned router is more efficient. Maintain each engine's own Pareto frontier and compare architectures qualitatively. |
| Full storage boundary differs (Qdrant segment artifacts vs PostgreSQL relation/index/heap/database bytes) | A single “index size” figure would compare unlike objects. | Keep engine-specific storage accounting; define index-only versus total-vector bytes before any cross-engine ratio. |
| Small (80-row) held-out panel and single build/run per setting | Uncertainty and build variance are not estimated; queries are not independent repetitions of a fixed population. | State this limitation. No additional static sweep is warranted without a preregistered inferential target. |

## No additional MetaCentrum run is currently indispensable

The existing static run already answers PostgreSQL's exact/IVFFlat/HNSW/LMI retrieval-cost curves on the held-out panel. A second 10M PostgreSQL run would not remove the Qdrant model-hash or timer-boundary issues. A second full Qdrant run would be similarly uninformative until the exact model/data generation is pinned and the benchmark contract is aligned. Neither submission is approved by this gap decision.

If a thesis chapter needs to state that the two cross-engine LMI configurations use identical learned weights, conduct the bounded audit below **before** making that claim:

1. Trace `qdrant_router_sha256` in the PostgreSQL pin to the exact input file and serialization stage.
2. Hash the `lmi_router.bin` and `lmi_state.json` from the accepted Qdrant collection used by `queries.full.jsonl`; compare accepted generation, manifest, state and source commit pins.
3. Convert the Qdrant file through the tracked importer and prove deterministic model output on fixed Float32/halfvec probe vectors. Record per-logit maximum absolute and ULP differences.
4. Compare corpus and query source IDs/hashes and inspect normalize/Float16 conversion order using a small exact set, including all cross-reference top-10 disagreement rows.
5. Only then upgrade the classification from “same model architecture/configuration” to “same frozen weights and input contract.”

This work must be a new immutable audit artifact; do not alter accepted run JSON or query files.

## Frozen static baseline references

- PostgreSQL full halfvec results: `native/lmi/experiments/verified_sisap10m_full.json` and `SISAP10M_METACENTRUM.md`.
- PostgreSQL 300K halfvec and Float32: `native/lmi/experiments/verified_sisap300k.json` and `SISAP300K.md`.
- PostgreSQL LMI numerical contract: `native/lmi/experiments/CLIP.md` and the 10M full report's independent Float64/tie audit.
- Qdrant accepted run, full raw query archive and separate historical Qdrant LMI/IVF/HNSW campaigns remain in the Qdrant repository/workspace and are referenced, not copied or rewritten here.
- Shared-query derived output: `docs/research/static_shared_query_summary.json`; source raw results stay excluded from Git.

## Gate for restarting static experiments

A new static run is justified only if one of these falsifiable requirements arises:

- A provenance audit proves the current query archive is not the intended accepted Qdrant generation and no valid query archive exists.
- A numerical-contract test shows a non-tie scoring or routing error that affects accepted correctness.
- A preregistered matched-recall experiment defines identical data, exact truth, query rows, k, effort accounting, host/cache/timing boundary, repeats and storage accounting.
- An accepted result fails independent artifact validation.

Until such evidence appears, move forward to lifecycle-correct native DLI design and tests rather than spending resources on more synthetic or duplicate static sweeps.
