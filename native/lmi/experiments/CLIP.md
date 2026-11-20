# Real CLIP preflight with the retained Qdrant router

The trained source is the 300K v3 Float16/Cosine index from the November 11 parity experiment, produced by historical Qdrant mainline `9b12d583b1bf9df802b2cc420244bd3c24732d86`. It uses 32,768 sampled points, 548 buckets, architecture 768→512→548, 30 epochs and seed 42. Its router and state SHA-256 values match the parity report. The PostgreSQL experiment uses these weights and rebuilds its own postings. It takes the first 10,000 corpus rows without sampling or retraining. This subset overlaps the original training population. Query rows 20–39 are warmups and 500–599 are held out from this PostgreSQL run. The chosen effort grid is descriptive. The probe count was not selected from these test queries for a later confirmatory claim.

The exporter verifies Qdrant state v3 / router format 1, layer sequence and shapes, weights and biases, and consumes the binary exactly. The golden test uses NumPy ordered Float32 accumulation to emulate the inspected scalar Rust bias-first loop. On eight prepared, identically normalized CLIP queries the C diagnostic matched all 548 logits and all ranks exactly after Float32 round-trip. That validates arithmetic on the supplied inputs. Actual PostgreSQL builds/scans normalize via pgvector. For halfvec, normalization includes a second half rounding before widening the inputs to the network. This is a different contract from Qdrant router invocation and from its Float16 scorer.

| Type | Method / effort | R@10 | R@30 | Median SQL ms |
|---|---|---:|---:|---:|
| vector | Exact | 1.000 | 1.000 | 37.651 |
| vector | HNSW / 40 | .980 | .9650 | 1.363 |
| vector | IVF / 16 | .960 | .9467 | 2.496 |
| vector | LMI / 128 | .984 | .9617 | 8.093 |
| halfvec | Exact | 1.000 | 1.000 | 7.043 |
| halfvec | HNSW / 40 | .978 | .9653 | .636 |
| halfvec | IVF / 16 | .961 | .9433 | 1.349 |
| halfvec | LMI / 128 | .983 | .9610 | 4.424 |

At the shared measured target of at least .97 Recall@10 and .96 Recall@30, HNSW 40 has the lower median than LMI 128 on both tracks. This is one warmed, fixed-order WSL preflight and does not establish a population-level speed ratio. IVFFlat used 100 lists compared with the transferred router's 548. The full manifest retains every grid point, separate default and diagnostic plan checks, p95/p99, storage, build times, precision, and workload identity. It is the right evidence for this comparison. Qdrant’s historical full SISAP gold over 300K or 10.12M vectors cannot be used as exact truth for the 10K subset.

The independent Float64 heap-representation oracle matched PostgreSQL exact top-30 sets for 100/100 queries on both tracks. At 548 probes LMI scanned all eligible candidates. Float32 matched exact top-30 sets on 100/100 and ordered IDs on 99/100. Halfvec matched sets on 96/100 and order on 38/100. All four halfvec set differences are at small but nonzero Float64 score gaps, about 0.000053 to 0.000122. The normalized half inner-product scorer can therefore reorder close neighbors versus heap cosine. The reconstructed candidate upper bound was 1.0 at 548 probes for both. No returned LMI ID fell outside the independently reconstructed candidate set. The direct count on diagnostic query 21 rose from 191 at 8 probes to all 10,000 at 548. Candidate means across the held-out panel are reconstructed separately. Named ANN plans were verified for representative timed configurations, while normal planner preference varied with effort.

Heap storage also differed. For these narrow 768-D tables, Float32 used 0.52 MB of main heap plus 41.43 MB of TOAST relation and index; halfvec used 16.78 MB heap plus 8 KiB of TOAST. LMI index size was 47.33 MB and 22.08 MB, respectively. This is an index that stores scoring values. The result should not be compared as though it used Qdrant’s compact offset postings.

Qdrant’s later Tier 3A validation-locked test at the .95 R@10 target recorded IVF 16 at .951 and 20.50 ms, and native LMI 30 at .958 and 34.86 ms. That motivates controlled IVF and statistical routing comparisons. These are direct Qdrant measurements on the full corpus. They have a different scale, precision, memory layout, and timing boundary. The local PostgreSQL synthetic prototype control remains separate, and this particular CLIP experiment does not include a same-partition centroid control.

## Reproduction

Build the disposable runtime using `bash native/lmi/tests/run_wsl.sh --learned`. Use Python with NumPy and h5py. Prepare into a new directory and pass the runtime root printed by the harness. Specify the retained index directory containing `lmi_state.json` and `lmi_router.bin`.

```bash
python native/lmi/experiments/clip.py prepare QDRANT_VECTOR_INDEX CORPUS_300K_H5 QUERIES_H5 NEW_INPUT_DIR
bash native/lmi/experiments/run_clip_wsl.sh PATCHED_SCRATCH_ROOT/root NEW_INPUT_DIR /path/to/python
```

The runner validates logits before retrieval and uses a separate private cluster. Raw evidence remains in scratch, outside Git. The archived manifest references table and index sizes, not total process RSS or concurrent throughput. There were no high-scale or HPC launches. Halfvec score-order semantics, more fault-injection coverage and a validation-locked real-data rerun are prerequisites for stronger claims.

## Phase profile

A separate instrumented run reused the disposable CLIP relations and verified ten executions of the LMI index scan via a parameterized lateral query for each track after warmup. At 32 probes, median model-page read, decode, and SHA-256 durations were 1.629, 1.672, and 1.058 ms in Float32 and 0.854, 1.004, and 0.683 ms in halfvec. Inference took 0.425 and 0.304 ms. Bucket ranking and sorting were smaller than either model loading or candidate scoring. [Profile manifest](clip_profile.json).

These durations come from an instrumented run with NOTICE logging and a correlated EXPLAIN plan. Do not add phase medians to the uninstrumented p50 or infer wins from them. Page traversal and candidate scoring are measured together. Heap fetches, TOAST and normalization are not separately timed. The phase split motivates evaluation of an immutable relcache-scoped model cache; caching has not yet been implemented or validated. Reproduce by building the instrumented runtime and passing its root and the stopped database scratch directory to `profile_clip_wsl.sh`.

An opt-in cache now uses the index descriptor's `rd_amcache` slot, with one immutable decoded model in `rd_indexcxt`. Every load still validates the metapage and its generation digest. A hit skips model-body reads, decoding, and hashing. PostgreSQL owns invalidation of the descriptor; the same-backend test rebuilt with intentionally different weights, observed the new assignments, and rolled back to the old ones. Cached copies do not point into scan memory. Full payload checksum validation happens on a cache miss. A populated cache can therefore retain a validated image if the physical payload changes unexpectedly in place. Disable caching to diagnose storage corruption.

Use `SET lmi.cache_model=on` to opt in for the session. The profile comparison toggles it per query, alternates pair order, and checks ordered result identity. Warm median SQL time dropped from 4.336 to 1.518 ms for Float32 and from 4.180 to 1.163 ms for halfvec at 32 probes across 100 paired queries per track. [Cache manifest](clip_cache.json). These are in-process warm measurements on one host. The cached result does not establish cold-start gains, bounded aggregate memory across many relations or sessions, or superiority to the established ANN baselines. Each cached model consumes memory in its backend until relcache invalidation or release.
