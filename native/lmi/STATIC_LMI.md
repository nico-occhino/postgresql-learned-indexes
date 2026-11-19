# Static LMI 0.2 engineering checkpoint

PostgreSQL 18.6 and pgvector revision f37c13f68b57d2c3472b2214fbcff699d6d34876 are the tested combination. Stage 1 remains the default extension version and a reproducible exhaustive control. Select version 0.2 in a fresh database with the patched pgvector binary.

```sql
CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.2';
-- Insert the frozen binary from an offline model export into
-- lmi_research.models(name, payload). Retain the row for future REINDEX.
CREATE INDEX example_lmi ON example
  USING lmi (embedding lmi_research.lmi_cosine_ops)
  WITH (lists = 8, model_name = 'example-v1');
SET lmi.probes = 2;
SELECT id FROM example ORDER BY embedding <=> '[...]'::vector LIMIT 10;
```

Use `bash native/lmi/tests/run_wsl.sh --learned` from the project root in Ubuntu 26.04 WSL. It stages a pinned PostgreSQL runtime in scratch and uses a private Unix socket. It leaves test logs in the printed scratch directory. This extension requires a dependency-matched server build and is a research implementation.

## Access method and storage

The overlay modifies only a scratch copy of pinned pgvector source. Its exact anchors are checked before replacement. It retains upstream licensing and calls the IVF callbacks from the same binary. The new `ivf_lmi_handler` installs distinct LMI reloptions and disables parallel build/vacuum callbacks. Ordinary IVFFlat still uses centroid selection and HNSW has its own AM. Version 0.1 retains the original shim for its separate fixture.

Model format LMI1 carries dimensions, hidden width, bucket count, and little-endian IEEE float32 tensors. Its two layers use ReLU then linear logits. The query and index-entry paths reuse pgvector's cosine normalization. Argmax assigns corpus/insert vectors, and descending logits with smaller bucket ID first choose the probes. Model preparation is offline. The backend has no ML runtime dependency. This release supports `vector` only. The numeric contract is specific to the released C loops and pgvector normalization. Parity with a Qdrant-exported model is pending.

Regular logged build reads the registry through a parameterized SPI SELECT under the running role, validates dimensions and tensor bounds, then populates list pages using the frozen assignment. Index entries hold normalized vectors and heap TIDs. After posting pages, the build appends contiguous model chunks using the existing Generic WAL page machinery. It then publishes the first chunk, byte count, and SHA-256 digest on the index metapage, whose learned format version is 3. Readers validate lengths, bounds, dimension/bucket agreement and digest before inference. Existing scans and inserts work without the registry. REINDEX reads the named registry row again, so maintain immutable versioned rows if the same model must be reused. The catalog owns the import reference, and the relation owns the accepted model and postings.

For each ordered scan the model ranks lists and fixes the probe set before sorting and emitting TIDs. Probe count clamps to the bucket count. There is no learned-to-exact fallback. PostgreSQL applies heap MVCC and residual predicates. This can cause underfill when a filter excludes all candidates in a probed subset. All-bucket scanning is the exhaustive candidate control for indexable nonzero, non-NULL values. Result ties need separate treatment because the ordering operator and normalized scoring can differ in rounding.

Insert uses the same frozen model to find a bucket and then delegates page mutation to IVF. Existing IVF bulk delete consults PostgreSQL's dead-TID callback. No custom visibility resolver is used. Build and mutation still rely on audited uses of PG-managed buffer locks and Generic WAL. Scan/insert currently reload and validate the entire model per invocation. That is a cost to isolate before considering a safe generation-keyed cache. Centroid placeholder values retain the upstream directory entry width.

## Development journal

- Stage 1 checkpoint a086f6c passed its existing build, visibility, maintenance and restart fixture.
- The first overlay verified a 2→2→2 model and fixed-probe results. A benchmark-sized model exceeded the catalog row limit when encoded in a reloption. Version 0.2 now imports through a registry and persists its own model pages.
- The verified suite checked the expected index scan, two distinct buckets, equal-logit tie selection, all-bucket order, rollback, committed insert, indexed-value update, delete/VACUUM, REINDEX, registry independence for scans, filtered underfill and rejection of an incompatible model. Counter assertions distinguish one and two probes and observe zero fallbacks.
- A two-session check held a repeatable-read snapshot across a concurrent commit. An immediate shutdown after a checkpoint, committed REINDEX and interrupted insert tested one WAL replay scenario. On restart LMI returned committed rows with the rebuilt model and excluded the interrupted insert. This covers one sequence. It does not establish correctness under arbitrary fault injection.
- WSL is the verified runtime. Windows runtime was blocked by Code Integrity during Stage 1. The learned overlay has not been qualified on Windows.
- Remaining gates include deliberate physical corruption, interruption mid-build/page publication, TID reuse, concurrent VACUUM and stress, quantitative stage profiling, halfvec and Qdrant-model numerical parity. HPC requires those controls and real-data local preflights.

See [test matrix](tests/matrix.json). Source references include the [pinned pgvector source](https://github.com/pgvector/pgvector/tree/f37c13f68b57d2c3472b2214fbcff699d6d34876), [PostgreSQL AM callbacks](https://www.postgresql.org/docs/18/index-functions.html), and [Generic WAL](https://www.postgresql.org/docs/18/generic-wal.html).

The [structured 10K comparison](experiments/README.md) records the first four-method local measurement and its limitations.

## Version 0.3 precision and model identity

Install 0.3 into a fresh database with the correspondingly patched binary. Stage 1 remains 0.1, and the previous vector-only SQL entry point remains 0.2. No in-place SQL upgrade is supplied. Keep a copy of each verified build when reproducing older experiments.

The new cosine opclass is `lmi_research.lmi_halfvec_cosine_ops`. Build and insert store pgvector-normalized half values. The ordered scan uses the same pgvector halfvec scorer and keeps values in half precision for candidate scoring. The router widens the normalized, rounded half coordinates exactly once and accumulates scalar Float32 logits with contraction disabled in the WSL build. The Float32 opclass keeps its own Float32 normalization and scoring. Neither representation implies identical Qdrant preprocessing or SIMD scores.

Use `model_sha256` with `model_name` for a versioned model identity. A changed registry row then fails a rebuild before publication, while existing scans and inserts continue to use the original relation-local model. The digest option is optional for earlier experimental configurations. Owners can explicitly change or remove the pin, so record it in every experiment. Version 0.3 also exposes `router_logits(bytea, vector)` for raw numeric fixtures. It does not normalize its input.

The WSL gate passed named halfvec index selection, one- and all-bucket retrieval, magnitude-independent routing on the fixture, zero/NULL entry exclusion, a halfvec insert, equal raw logits, and pinned REINDEX rejection after a registry mutation. The pre-existing Float32, snapshot, and bounded WAL regression passed again. The initial compiler failure was fixed with declarations for the two pinned pgvector normalization symbols.

The [CLIP preflight](experiments/CLIP.md) records Qdrant export parity, both precision tracks, and all-bucket score-boundary differences.

The optional `--learned --corruption` test flips a model weight bit in a stopped disposable cluster with page checksums disabled. The index rejects that weight via its own SHA-256 rather than relying on the page checksum.

The final WSL native regression measured 875 reused heap tuple identifiers after indexed updates, deletion and VACUUM, then verified 2,000 unique live rows on the named LMI path. The halfvec numeric boundary differences, bounded phase profile and opt-in cache trade-off are recorded in the CLIP report. Broader concurrency and WAL publication faults remain open.


## v0.4 stored-value cosine scoring

The frozen router still assigns and probes normalized coordinates. The v0.4 index stores the original pgvector datum in each posting and calls the same overloaded cosine distance function as SQL `<=>` for candidate ranking. Build and insert both store raw values. This avoids a second binary16 rounding of the scoring values. Old extensions retain their own metadata formats and scoring contracts. The research extension has no in-place v0.3 to v0.4 upgrade path. Install v0.4 in a clean database and rebuild the index.

On the real CLIP 10K preflight, four queries changed top-30 membership despite scanning every bucket. An isolated replay of those four queries compared exhaustive SQL, exhaustive legacy `l2_normalize(v) <#> l2_normalize(q)`, and a v0.4 AM scan:

| Query ID | Exact member | Legacy replacement | Stored-halfvec float64 cosine deficit |
|---:|---:|---:|---:|
| 22 | 499 | 6230 | 0.00005277 |
| 39 | 3503 | 4482 | 0.00012150 |
| 44 | 5361 | 3620 | 0.00010370 |
| 59 | 7072 | 6826 | 0.00005433 |

The original independent oracle agreed with SQL on all 100 top-30 sets. The legacy expression recreated all four substitutions, while the new AM matched all four exact ordered top-30 lists. The diagnostic plan used `diagnostic_lmi`, and the trace for each query reported 10,000 scores and zero fallbacks. SQL can legitimately return any order for equal distances. The regression fixture uses a strict cosine preference deliberately collapsed by binary16 re-rounding, with one row initially built and the other inserted.

The v0.4 fixture keeps a repeatable-read snapshot active across a concurrent committed delete/insert and VACUUM. It checks the old and fresh snapshots through the named AM, vacuums again after releasing the old snapshot, and checks the new index generation following REINDEX and immediate shutdown/replay. A second immediate shutdown interrupts an uncommitted REINDEX after its replacement was built. Recovery checks the previous relation path and ordered results. Physical model-weight corruption is rejected in both formats 3 and 4. These bounded fixtures exercise committed and unpublished relation generations. They do not inject death between individual model-page and metapage WAL records.
