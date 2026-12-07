# Sommerová source fidelity

The source reference is the supplied Emma_DLI.zip, SHA-256
99d9e1c1fc6d7f217dd1bb5dd9d944f35145bb77a2260ac1d797556f27c7cb28.
The supplied thesis describes compaction and routing in chapters 3 and 4. The
executable paths below fix the reproduction rules.

| Concern | Executable reference | PostgreSQL decision |
|---|---|---|
| Configuration | experiments/configs/index/bs_10_5k.yml | E1 uses buffer 5,000, arity 10, Bentley–Saxe, scratch training on empty levels and no deletion-triggered rebuild in this arm. |
| Fanout | bentley_saxe.py, _allocate_new_level | Learned level i is one-based, has arity^i buckets and nominal capacity b times that fanout. |
| Cascade | bentley_saxe.py, compact_recursive | First destination whose free space fits the buffer and shallower levels. Deeper levels remain active. |
| Model reuse | learned_metric_index.py, _train_procedure and insert | A nonempty destination skips training and assigns only source entries. A fresh or emptied destination trains from scratch. E1R changes the occupied-destination decision. |
| Sample size | sampling.py, select_sample_size | Sample without replacement with size min(N, max(100000, 40 B)) for the non-early-stopping configuration. The 100K threshold is a preferred target. |
| Fit | learned_metric_index.py and faiss_facade.py | Spherical FAISS labels, fixed 128 hidden units, ReLU, Adam at 0.001, cross entropy, batch 256, 10 epochs, no class weighting. |
| Routing | dynamic_learned_index.py, select_buckets_model_driven and _normalize_probabilities | Within-level softmax times arity^(i-1). Merge with a buffer bucket at priority 1 and stop after reaching the candidate budget by whole buckets. |
| Deletion | dynamic_learned_index.py, delete and _is_under_utilized | Source can detect population below b*arity^(i-1), but the baseline chooses no_rebuild. PostgreSQL retention and removal follow MVCC and VACUUM. |

The thesis describes normalization with a one-based geometric exponent. The
archive applies it to the zero-based position in the level array. The buffer's
priority stays fixed, so the difference can change whether the buffer is
selected. Empty learned levels contribute no routes. Empty buckets still
contribute logits to the within-level softmax. Dropping them after normalization
leaves the physical candidate count unchanged. PostgreSQL breaks equal priorities
by level and bucket ordinal. Torch float32 normalization and sort behavior are
not bitwise portability requirements. Population density is a distinct ablation
and uses P times level population divided by bucket occupancy.

The trainer takes stored halfvec values and uses the native cosine router's
numerical contract: widen to double for the norm, convert the normalized
coordinate through float32 and half before fitting. This adapts the source
Float32 inner-product experiment. Training uses an explicit seed per event and
an ordered snapshot manifest instead of the original process-global sampler.
PostgreSQL still scores actual candidate distances with stored halfvec cosine.
Bitwise agreement at normalization boundaries and across host libraries remains
an integration check.

The immutable Qdrant benchmark at 47ddac824db106014c47e3b56a439d514e921b81
used its own fixed 548-bucket trained segment configuration at 300K. Its later
source at 42ef487377e13a1542849f91ba6fd04b6f86a217 contains
dli_schedule.rs, dli_bucket_plan.rs, dli_native_route.rs, dli_maintenance.rs,
segments_searcher.rs and the generation/recovery test trail. G0's planner uses
one-based priority scaling. The optimizer can change physical segment
membership before descriptor activation, so the reviewed design can take
explicit exact fallback during that interval. Its 10M scaling driver uses
250K batches and buffer with its own query cohorts. The separate 300K and
scaling configurations are references and do not define E1.
