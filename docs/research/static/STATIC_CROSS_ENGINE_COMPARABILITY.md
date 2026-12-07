# Static cross-engine comparability audit

**Audit date:** 2026-11-20
**Branch baseline:** `feature/native-dli`, branched from verified static commit `4c94905742d7f33a8ff8991e0db211bea4aa1e8b`
**Purpose:** reconcile accepted evidence without rerunning the 10M campaign. This document separates directly observed facts from qualification and inference.

> **Amendment, 22 November 2026.** The router-hash discrepancy is resolved
> ([audit §5](../architecture/AUDIT_2026-11-22.md)). `35df7ec2…` belongs to the 5 October Phase-G Qdrant
> collection `sisap2023_10m_f16_lmi` whose `queries.full.jsonl` this audit paired against;
> `332bf5a2…` is the accepted 28 October generation that PostgreSQL imported. They are
> separate trainings with the same configuration, not two encodings of one model.
> PostgreSQL's imported model is bit-identical in function to the accepted Qdrant router
> (0 ULP on 128 probes, `tools/router_parity_audit.py`). The Qdrant column below is
> therefore a different router's output; read it as same-configuration evidence only.

## Decision in brief

The archived Qdrant and PostgreSQL query outputs can be paired on **120 identical SISAP23 source query rows** (40 validation rows 1000–1039 and 80 held-out rows 2000–2079). We reanalyzed these files offline; no database or Qdrant server was queried and no benchmark was rerun. PostgreSQL exact halfvec top-10 sets overlap the official SISAP gold by 99.625% on the held-out cohort (77/80 query sets are identical; minimum per-query overlap is 9/10). The four non-identical test sets are therefore preserved as numerical-contract evidence, not “fixed” by changing ground truth.

This is a **matched-query reanalysis**, not a fully matched cross-engine experiment. The recorded Qdrant LMI segment router file SHA-256 (`35df7ec2…`) differs from the frozen router artifact SHA-256 in the PostgreSQL run pin (`332bf5a2…`). Those may be different serialization layers, but that relationship has not been verified. The Qdrant and PostgreSQL latency boundaries and hardware/cache protocols also differ. Do not claim an engine speed ratio or exact model-weight parity from this comparison.

## Sources and provenance

| Evidence | Run identity and source | Verified facts | Limitations |
|---|---|---|---|
| PostgreSQL full run | PBS `25751324.pbs-m1.metacentrum.cz`; report [SISAP10M_METACENTRUM.md](../../../native/lmi/experiments/SISAP10M_METACENTRUM.md); machine-readable [manifest](../../../native/lmi/experiments/verified_sisap10m_full.json); ignored raw archive `results/sisap10m-full/25751324.pbs-m1.metacentrum.cz/` | Exit 0; PostgreSQL 18.6, pgvector 0.8.7; 10,120,191 rows; halfvec; 120 query observations/configuration; exact SQL ground truth; corpus source hash `f5868d6e…`; code revision `ec8f5177…`; AMD EPYC 9554, 8 CPUs, 128 GiB requested, node-local XFS SSD. | One successful run per index build; 80 test queries; scheduler reported all requested RAM consumed. No repeated-run variance or concurrent throughput study. |
| Qdrant full query archive | `Qdrant checkout: work/phase_s3/sisap2023/10m-f16/queries.full.jsonl`; acceptance summary `full.acceptance.json`; execution record `full.execution.json`; query summary `queries.full.summary.json` | 9,980 measured queries after 20 warmups; 10,120,191 points; Float16/cosine; 3,162 buckets, sample 250K, hidden width 512, `nprobe=4`; accepted LMI route did not mutate during evaluation; query records include official gold top-10 IDs, returned top-10 IDs, candidate count and HTTP elapsed time. | This archive has no directly matching PostgreSQL 30-neighbor Qdrant result list. Qdrant gold is official SISAP Float64 evaluation; this directory's manifest does not provide a corpus SHA-256 comparable to the PostgreSQL input hash. |
| Qdrant frozen-router pin imported by PostgreSQL | [sisap10m_router_pin.json](../../../native/lmi/experiments/sisap10m_router_pin.json) | Same declared shape 768→512→3162, same nominal training configuration, accepted model/state/generation pins and imported model hash. | Router artifact hash in this pin is `332bf5a2…`; the evaluated Qdrant segment hash recorded by its query summary is `35df7ec2…`. Until the representation/conversion chain is independently reconciled, byte identity and function identity are **unverified**. |

The raw per-query artifacts remain ignored by Git; the accepted run manifests and hashes stay in the repository. The offline join implementation is [analyze_static_shared_queries.py](../../../tools/analyze_static_shared_queries.py), and its compact derived output is [static_shared_query_summary.json](../static_shared_query_summary.json). Reproduce it by supplying the two archived raw paths shown above. The script refuses missing/duplicate source rows, incomplete cohorts and duplicate observations.

## Shared-query results

The table uses the **80 held-out source query rows 2000–2079**. Recall is a mean over per-query ID overlap divided by `k`. PostgreSQL R@10 is shown against both PostgreSQL exact SQL and official Qdrant gold; PostgreSQL R@30 is only defined against its own exact top-30 output. Qdrant raw output contains only top 10, so its R@30 is unavailable.

| Engine / method | Configuration | R@10 vs PG exact | R@10 vs SISAP official gold | R@30 vs PG exact | p50 / p95 / p99 ms | Timing boundary |
|---|---|---:|---:|---:|---:|---|
| PostgreSQL exact | sequential exact SQL | 1.0000 | 0.99625 | 1.0000 | 4,900.50 / 6,835.74 / 7,213.37 | server-side SQL workload |
| PostgreSQL HNSW | `ef_search=80`, m=16, ef_construction=128 | 0.92375 | 0.92375 | 0.93125 | 4.06 / 5.99 / 9.17 | server-side SQL workload |
| PostgreSQL HNSW | `ef_search=320`, m=16, ef_construction=128 | 0.96625 | 0.96625 | 0.97417 | 11.77 / 18.10 / 24.41 | server-side SQL workload |
| PostgreSQL IVFFlat | `probes=16`, lists=3,162 | 0.93625 | 0.93875 | 0.93875 | 68.91 / 99.20 / 111.66 | server-side SQL workload |
| PostgreSQL IVFFlat | `probes=512`, lists=3,162 | 0.98875 | 0.99000 | 0.99500 | 1,823.38 / 2,062.67 / 2,100.34 | server-side SQL workload |
| PostgreSQL LMI | uncached model, 64 learned buckets | 0.98000 | 0.97625 | 0.97458 | 188.14 / 233.24 / 251.85 | server-side SQL workload |
| PostgreSQL LMI | uncached model, all 3,162 buckets | 0.99375 | 0.99250 | 0.99917 | 9,521.76 / 9,794.55 / 9,877.71 | server-side SQL workload; near exhaustive candidate scoring |
| PostgreSQL LMI | cached model, 64 buckets | 0.98000 | 0.97625 | 0.97458 | 198.96 / 250.49 / 268.85 | server-side SQL workload; separate cache-on run |
| Qdrant LMI | accepted route, declared `nprobe=4` | 0.81250 | 0.81625 | unavailable | 13.51 / 17.75 / 19.66 | Qdrant HTTP request elapsed time |

The full sweep and the 40-query validation cohort are preserved in the JSON summary. The selected PostgreSQL rows above are **illustrative points**, not a new matched-recall winner table: they use different search budgets, and the Qdrant router-weight identity is unresolved. The accepted PostgreSQL report's predeclared validation-selected comparisons and Pareto analysis remain authoritative for PostgreSQL.

### Interpretation

- PostgreSQL exact SQL has very high set agreement with SISAP's official gold, but not perfect agreement. On the held-out panel, 77 of 80 top-10 sets match fully; three differ by one neighbor (mean set recall 0.99625). On validation, 39/40 are exact sets. Preserve the SQL and official references as separate.
- Qdrant LMI's returned IDs have mean R@10 0.81625 against official gold and 0.81250 against PostgreSQL exact on the shared held-out rows. The 0.00375 difference in references shows why reference identity must accompany recall. This is consistent with the Qdrant campaign's broader accepted evaluation but is not a direct same-weight test until the file-hash discrepancy is explained.
- The PostgreSQL LMI all-bucket path approaches the exact reference on this panel (99.375% R@10 and 99.917% R@30 against SQL) at near-exhaustive cost. Selective points have much lower latency but measurable routing/candidate loss. The HNSW and IVFFlat points show their own quality/cost curves.
- The Qdrant latency is HTTP-level and the PostgreSQL values are the run's server-side SQL timings. Query identities are paired, but machines, warm cache state, timer boundary and routing configuration are not matched. The numerical values must not be divided or presented as engine-level speedup.
- Qdrant's candidate count is recorded in the raw query archive. The PostgreSQL result CSV alone does not carry a per-query candidate count for every method, so this report does not claim cross-engine candidate parity. Native LMI work traces and plan evidence remain in the PostgreSQL archive/manifest.

## Comparability matrix

| Dimension | Status | Finding / required qualification |
|---|---|---|
| Corpus size and declared source | **Configuration matched; content hash not fully cross-verified** | Both runs report 10,120,191 SISAP23 CLIP-768 vectors. PostgreSQL independently pins and verifies source hash `f5868d6e…`; the queried Qdrant archive lacks a comparable corpus hash. |
| ID and ordering | **Strongly supported, not bitwise proven end-to-end** | Both use SISAP 1-based point IDs. Shared SQL exact/official gold neighbor sets agree on 116/120 rows completely and differ by at most two IDs per query in this cohort. |
| Stored dtype | **Nominally matched** | Qdrant vector configuration says Float16; PostgreSQL uses `halfvec`. Matching dtype labels do not establish equal post-preprocessing bits. |
| Stored vector bits / normalization | **Unresolved** | Qdrant says cosine preprocessing normalizes vectors; PostgreSQL exact scoring uses stored halfvec values and pgvector cosine operator semantics. Positive rescaling is mathematically invariant but normalization-before-Float16 rounding can alter values and near-tie ordering. The run artifacts do not establish identical stored bytes. |
| Query inputs | **Source rows matched** | Both select source query rows 1000–1039 and 2000–2079. Qdrant queries originate in official Float32 HDF5; PostgreSQL copied/pinned the query source. Transformation/rounding order should be verified before bitwise claim. |
| Distance | **Metric matched; arithmetic not bitwise matched** | Both report cosine. PostgreSQL `<=>` and pgvector scoring, Qdrant's normalization and kernel can differ in accumulation precision, FMA/SIMD and tie ordering. |
| Model architecture | **Matched by config** | Both declare 768→512→3162 frozen router. |
| Model weights / preprocessing | **Unresolved** | Segment `lmi_router.bin` hash `35df7ec2…` vs imported router source pin `332bf5a2…`. Need trace conversion and reproduce the Qdrant model's outputs for fixed inputs before asserting equivalence. |
| Partitions / assignments | **Not directly compared** | Similar model shapes do not prove per-vector assignments match. No matched assignment dump is available in the paired summary. |
| Ground truth | **Distinct references retained** | PostgreSQL exact SQL exhaustively ranks its stored-halfvec relation; SISAP official gold uses its official distance/reference artifacts. PostgreSQL's independent exhaustive Float64 check found test top-10 overlap 0.9975 and top-30 overlap 0.99917, with the documented boundary ties. |
| k and tie policy | **Partially matched** | Shared top-10 IDs are compared as sets; official records use conventional ID overlap and no tie expansion. Qdrant output has no top-30 list. PostgreSQL exact top-30 remains the native LMI/IVF/HNSW truth. |
| Search parameters | **Different** | Qdrant accepted LMI records nprobe 4. PostgreSQL sweeps 16–3,162; its chosen points are not equal-work comparisons. HNSW and IVFFlat are PostgreSQL-only in this paired query artifact. |
| Latency boundary | **Not directly comparable** | Qdrant HTTP includes its request boundary. PostgreSQL records SQL timing in its driver. No calibrated common client, network, cache, concurrency or hardware protocol. |
| Hardware and cache | **Not matched** | PostgreSQL ran on an AMD EPYC 9554 node, 8 CPUs and local SSD. The Qdrant archive lacks a paired hardware/cache profile suitable for normalization. The full PostgreSQL job requested 128 GiB and scheduler accounting reported the full reservation used. |
| Index/database bytes | **Not comparable as one number** | PostgreSQL reports SQL relation index/heap bytes. Qdrant LMI postings/router, vector storage and segment files have separate ownership. Never compare Qdrant learned artifact bytes to PostgreSQL full relation or full database bytes without a defined accounting boundary. |

## Numerical contract and tie handling

The PostgreSQL ground truth remains `ORDER BY embedding <=> query LIMIT k` over all rows. The full-run report separately evaluated a blocked Float64 oracle over every stored-halfvec corpus vector. On the 80-query test panel, SQL exact versus that oracle had mean overlap 0.9975 at top-10 and 0.99917 at top-30. The two top-30 membership differences were zero-deficit boundary ties. The 120-query exact SQL-versus-LMI all-bucket audit also found changed ordering positions with identical recorded SQL distance bits; it did not substitute a new truth definition.

The official Qdrant gold also differs from PostgreSQL exact on three held-out top-10 sets. The per-query ID overlap identifies membership differences, but the Qdrant/PG shared summary does not provide PostgreSQL distances for every Qdrant-returned ID. Therefore this audit does **not** assign a cosine-score deficit to the three cross-reference differences or label them “ties” without score evidence. Existing PostgreSQL-only Float64/tie diagnostics remain the evidence for the PG/oracle comparison.

A future parity check, if needed, should use a small, deterministic set of the differing source query rows and the exact accepted source vectors/model artifacts. It should record raw stored half bits, normalized query/vector bits, preprocessed model inputs, logits and full-precision candidate scores for each engine. It is not required to freeze the static baseline or proceed with a separate dynamic implementation, but exact router-weight parity must remain an explicit unresolved item.

## Three separate scientific comparisons

1. **Within Qdrant:** use the accepted Qdrant LMI/IVF/HNSW/plain results and their own matched protocols. The independent Qdrant research reports describe historical campaigns and distinguish 9,980-query quality from 1,000-query repeated latency panels.
2. **Within PostgreSQL:** use the accepted PostgreSQL halfvec full-run sweep, validation-selected test points and machine-readable Pareto frontiers. This is the valid place to compare its exact, pgvector IVFFlat, pgvector HNSW and native LMI under shared SQL, dataset, query and plan checks.
3. **Cross-engine integration:** use the 120-row join above for shared-query ID recall and architectural observations only. Treat its timing and storage figures as separate instrumented systems, not matched performance ratios.

## Reproduction and provenance checks

From WSL, set `PG_PROJECT` to the PostgreSQL checkout and `QDRANT_ROOT` to the Qdrant checkout, with both existing raw archives available. Regenerate the derived summary with:

```bash
python3 "$PG_PROJECT/tools/analyze_static_shared_queries.py" \
  --postgres-csv "$PG_PROJECT/results/sisap10m-full/25751324.pbs-m1.metacentrum.cz/results.csv" \
  --qdrant-jsonl "$QDRANT_ROOT/work/phase_s3/sisap2023/10m-f16/queries.full.jsonl" \
  --output "$PG_PROJECT/docs/research/static_shared_query_summary.json"
```

This regenerates a derived compact summary only. It does not change the accepted raw archives or experimental manifests.
