# C-CLI replay and numerical dispatch

**Descriptive diagnostic, 1 December 2026.** The W3 archive
comparison found eight differing boundaries, including C-CLI.
This local probe uses synthetic data. It evaluates no test
queries and changes no benchmark job, threshold or source.

## What diverged locally

The fixture uses 1,400 initial 768-dimensional halfvecs and
three batches of 300 skewed inserts. It drives the original
trainer and PostgreSQL CLI 0.1 build, insert, split and census
paths. Each replay uses a fresh database in the same disposable
local cluster. The input corpus, sample indices and build seed
match. FAISS and Torch each use one thread. In two separate
processes per setting, the generic and AVX2 kernels each
reproduce their own model, ordered bucket map and point
assignments exactly across all four batches.

Changing only `FAISS_OPT_LEVEL` from generic to AVX2 produces
different model bytes at batch 0, in the standalone trainer probe
before PostgreSQL builds the index. The sampled Float32 inputs
and k-means labels match. Of 23,808 build centroid components,
9,498 differ, with maximum absolute difference 2.24e-8. An
isolated FAISS L2 renormalization probe on the same input differs
in 114,432 components by at most 4.47e-8. The direct inner-product
score probe agrees for these vectors. Spherical k-means
renormalizes its centroids in FAISS. The controlled result
identifies dispatch-dependent floating-point arithmetic, including
the normalization path. It does not isolate a particular
instruction or exclude other numerical differences on another
fixture. The first divergence is upstream of PostgreSQL hash
iteration, posting writes and maintenance scheduling.
[FAISS 1.11.0 clustering source](https://github.com/facebookresearch/faiss/blob/v1.11.0/faiss/Clustering.cpp)

| Batch | Path | Model bytes match across kernels | Training samples match | Live IDs assigned to a different bucket |
|---:|---|---|---|---:|
| 0 | Build | No | Yes | 0 / 1,400 |
| 1 | Split | No | Yes | 0 / 1,700 |
| 2 | Split | No | Yes | 18 / 2,000 |
| 3 | Split | No | No | 598 / 2,300 |

The stable bucket-ID map matches across kernels throughout.
The membership counts compare the actual stable bucket of each
visible point obtained from PostgreSQL, rather than inferred
nearest labels. Point 1423 is among those assigned differently
after batch 2. Once membership diverges, subsequent affected
pools and training inputs can differ even with the same seed.

## What the archive establishes

W3 C-CLI jobs 26159689 and 26175255 have matching models through
batch 2. The first difference is the batch-3 split. All 130
sample records, cluster metadata and 599 allocated bucket
positions agreed, while the model hash and two bucket counts
differed. By batch 4, sample manifests also differed. Both jobs
record single-thread FAISS 1.11.0 and the same library versions,
but executed on different CPU models. The archive has no loaded
FAISS kernel identifier, intermediate centroid bytes or canonical
per-bucket memberships. The local experiment demonstrates a
specific mechanism capable of producing this pattern. It cannot
identify the original hosts' effective arithmetic path. Their
different bucket populations already show that the historical
difference was more than a change in serialized model bits.
The primary replay boundary comparison remains descriptive.

## Reproduce

Use the disposable PostgreSQL 18.6 cluster built by
`bash native/lmi/tests/run_wsl.sh --cli-storage`, restarted on
its private Unix socket. Use Python 3.12.14, FAISS 1.11.0,
NumPy 2.2.6 and Torch 2.7.1+cpu. The same pinned runtime and CPU
must expose an AVX2 implementation for both settings to be tested.

```bash
for case in split_generic1 split_generic2 split_avx2_1 split_avx2_2; do
  kernel=generic
  [[ "$case" == split_generic* ]] || kernel=AVX2
  FAISS_OPT_LEVEL="$kernel" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
    "$TRAINER_PYTHON" -m native.cli.tests.centroid_dispatch_replay \
    --socket "$PRIVATE_SOCKET" --case "$case" --out "$DIAGNOSTIC_OUTPUT"
done
```

[Derived replay and arithmetic evidence](../CLI_PG_CCLI_DISPATCH_AUDIT.json),
SHA-256 `c0b0848d1da7c31d108b95490f7e94a7baec6917f12f0e7a09d7071058cb8f38`.
No dispatch policy or benchmark binary was changed.

## Future manifests and explicit pin

Post-benchmark runs record the loaded FAISS optimization level,
kernel module, compile options and the requested level in the
trainer runtime manifest. The same fields flow into primary
`run.jsonl`, calibration manifests and trainer CLI artifacts.
Auto-dispatch remains the default.

For a new local run set `FAISS_OPT_LEVEL=generic` (portable) or
select an installed kernel supported by the host, such as
`FAISS_OPT_LEVEL=AVX2`. For a **newly staged** PBS job include
`FAISS_OPT_LEVEL=generic` in the job's `-v` variable list. The
launchers pass that value through the clean container environment.
The trainer rejects a requested level if FAISS loaded a different
extension, including a fallback to generic. The pin controls one
source of variability and does not guarantee bitwise equality
across CPUs or builds. Previously sealed job inputs and manifests
retain their original format.
