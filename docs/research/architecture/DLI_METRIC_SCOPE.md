# Temporal DLI metric scope

**Updated 13 December for the 10 January 2027 results freeze.** Keep the
validated release cosine-only. Treat Euclidean and inner-product DLI
as future work on a separate engineering revision. This note proposes
no change to the running experiments. The [A9-PG dataset freeze](../task43/a9pg/PROTOCOL.md)
retains seven datasets. All passed input validation. Five are cosine candidates.
AG News and llama require a separate native build decision.

The temporal build explicitly requires halfvec cosine
(`native/dli/fork/dli_am.c:213–221`). Maintenance assignment and scan
routing normalize halfvec inputs before model inference
(`dli_am.c:387–390`, `dli_postings.c:630–643`). The trainer applies
the corresponding storage-aware normalization and learns spherical
k-means labels before fitting the LMI classifier
(`native/dli/train_router.py:60–123`). This contract spans training,
ingest, maintenance, scan dispatch, and experimental admission.

| Boundary | Euclidean (L2) | Maximum inner product (IP) |
|---|---|---|
| SQL operator class | Separate halfvec L2 class keyed to ascending `<->`. Use the intended opclass at build and match it in the planner. | Separate halfvec IP class keyed to ascending `<#>`, which returns negative dot product. |
| Teacher and features | Use raw stored-halfvec values widened to Float32 for ordinary L2 k-means. Assign labels by minimum squared L2, preserving magnitudes. Squared L2 preserves ordering in real arithmetic. | Maximum-IP query routing must preserve the stored vector magnitudes. A raw dot-product centroid teacher requires a norm constraint or another defined objective, since unconstrained centroid maximization has no finite optimum. Evaluate a bounded dot-product teacher or a pinned asymmetric MIPS transform with explicit norm bounds and overflow/refit rules. Fix the teacher before evaluating. |
| Serving and publication | Use the same feature transform for build, buffer insert, append, reassign, query and training export. Bind metric and preprocessing identity to each model and generation. Preserve the existing cosine page and model identities or explicitly version them. | Apply the same deterministic document transform across ingestion and maintenance, and the declared query-side transform at scan time. Validate model/metric compatibility before publication. Test additions whose norms exceed any bound selected at training. |
| Posting scoring | Use the pgvector halfvec L2 operator semantics across sealed levels and the buffer, with comparable scores before merging. Score stored values and the SQL query representation. | Score negative dot product on stored halfvec and the SQL query representation. Preserve its sign and ranking through candidate sort, executor ordering and tie resolution. Keep transformed routing vectors separate from scoring values. |
| SQL gold and independent validator | Force and verify the sequential exact path over the same visible heap. Compare against exhaustive Float64 Euclidean ranking, report quantization and rank-30 tie bands, and check full coverage. | Build sequential SQL gold with ascending negative dot product. Cross-check with exhaustive Float64 negative dot product. Include mixed signs, zeros, large magnitude differences, and cases where cosine and IP rank differently. |

Dispatch is part of the change. The existing cosine scoring fixtures
and R3 oracle assume cosine (`native/dli/fork/dli_postings.c:785–805`,
`native/dli/experiments/r3_validation.py:27,180–193`). Search both
the frozen and mutable postings with the same operator as the
matching SQL plan. Test ordinary and prepared plans, metric-appropriate
tie policy, NULL and zero-vector handling, full-coverage exact parity,
and native halfvec rounding. Zero vectors are valid for finite L2 and
IP inputs. The cosine policy needs its own separate validation. Repeat
MVCC, publication, restart, recovery, corruption and VACUUM gates
whenever on-disk identity or dispatcher behavior changes.

**Existing controls.** Pinned pgvector
`f37c13f68b57d2c3472b2214fbcff699d6d34876` already defines
`halfvec_l2_ops`, `halfvec_ip_ops` and `halfvec_cosine_ops` for both
IVFFlat and HNSW in `sql/vector.sql:819–859`. A separate exact SQL
oracle and suitable data are sufficient to test those controls without
changing the DLI access method. IVFFlat's IP class uses spherical support
functions for its clustering path. Its serving operator still ranks by
negative inner product. [Pinned pgvector operator classes](https://github.com/pgvector/pgvector/blob/f37c13f68b57d2c3472b2214fbcff699d6d34876/sql/vector.sql#L819-L859)

**Effort and release risk.** Engineering estimate only. Allow roughly
one to two weeks for an L2 prototype plus fixture and lifecycle gates,
and another two to three weeks for IP teacher selection, implementation
and validation. Dataset evaluation and freeze review take additional
time. Incorrect dispatch can silently compare results scored with
different objectives, and an incompatible model publication can affect
the validated cosine path. The current freeze has a narrower, already
validated metric scope. Keep both additions out of that release.

**Author decision, 30 November 2026.** The 20 December PostgreSQL
results freeze keeps temporal DLI cosine-only. Qdrant's gated A9
research build supports Euclidean and inner product on its own
release path. The current PostgreSQL release has no A9 runs and
supports no temporal DLI inference for those objectives.
