# Llama W1 diagnostic, 15 December 2026

Diagnostic 26532128 repeated the failure of 26515988: batch 17, query 805, mutual tie containment between the
PostgreSQL exact top 30 and the float64 reference. The gate, grid and tie width were unchanged. **The primary window
stays failed, and Llama W1 HNSW stays unavailable.** The diagnostic adds no primary row.

**Logging gap.** The driver computed the candidate distances but did not write them: `task43_dpg.py` sets
`oracle["diagnostic"]` and the log line keeps only the fixed fields. The archive therefore holds both outcomes of the
gate but not the distances. They were recomputed on 15 December from the pinned corpus, plan and query
(222,229 live rows, equal to the plan), read-only and without a job.

| Rank (float64) | ID | Negative inner product | In the PostgreSQL top 30 |
|---:|---:|---:|---|
| 29 | 151102 | -28.910622588 | yes |
| 30 | 220521 | -28.758465867 | **no** |
| 31 | 113650 | -28.758465201 | **yes** |
| 32 | 155288 | -28.682647742 | no |

**Cause.** Ranks 30 and 31 are 6.7e-7 apart. pgvector accumulates the product in single precision. At magnitude 29 one
float32 step is 1.9e-6, and the accumulated error over 128 terms reached 1.8e-5 in a recomputation of ranks 27–36.
The fixed tie width, 128 × 2^-24 = 7.6e-6, does not scale with magnitude and is smaller than that error. An
eight-lane float32 sum of ID 113650 reproduces the PostgreSQL 30th distance (-28.758476). So this is rounding at a
near-tie, not a wrong index answer or a visibility defect. The index was not involved: both sides are exact scans.

The same limit could affect any inner-product query with large scores. Cosine and Euclidean runs are not affected by
this case. No gate changes follow from this note.
