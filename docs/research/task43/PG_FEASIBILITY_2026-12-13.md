# Consolidated feasibility proposal, 13 December 2026

Author approved all 71 feasibility jobs on 13 December. See the manifest for actual submissions. Use only sealed runtime
26336463, AMD excluding zenon, 8 CPUs, 96 GB RAM and 100 GB local SSD per node.
No primary decisions, no search tuning and no test query evaluation. Reading shared
plan metadata does not authorize evaluating test panels. All timings here are planning
allowances. Require exit 0, terminal evidence, clean server stop and archive hashes.
Log each submission and failure. Stop affected progression immediately on failed gates.

| Wave | Jobs | Nodes/job | Max h | Expected node-h allowance | Requested node-h | Persistent allowance |
|---|---:|---:|---:|---:|---:|---:|
| A14.3 CLI and C-CLI | 2 | 2 | 3 | 4 | 12 | 1 GB, 160 files |
| W3 two seeds plus W4/W5 | 16 | 1 | 2 | 8 | 32 | 1.6 GB, 400 files |
| A9 five cosine datasets W1/W2 | 50 | 1 | 2 | 25 | 100 | 5 GB, 1,250 files |
| Static LMI synthetic | 3 | 1 | 2 | 1.5 | 6 | 0.3 GB, 75 files |
| Total | 71 | | | 38.5 | 150 | 7.9 GB, 1,885 files |

Allowances assume 30 minutes per initial two-snapshot or static pilot and one hour
per paired gate, compared with 37 min for prior four-arm distributed gate 26348226.
The static 10,000-bucket case has no comparable runtime measurement. Start one per
independent path then expand as checks clear. Do not wait for the other studies.

## A14.3

Stage $A10/pg-feasibility-87fce45. Run task43_dpg.pbs with MODE=gate, S=2 and one
of ARMS=cli or ARMS=ccli. Override PBS defaults with 3 h, two chunks per above,
cl_zenon=False, place=scatter:group=cluster and the same cluster constraint across
both jobs. Verify host membership and identical CPU model both within and across jobs.
Supply IN, OUT_ROOT and LMI_ROOT as in the D-PG job. The 100K W1 validation plan
uses splitmix64(id) mod 2, 64 validation queries at 0,10,20, all intervening updates
with one awaited step per shard. Require two private head-local servers for reference,
42 shard checks, 192 independent global and 384 local exhaustive checks, 108 named
plans and 3,456 requests in each topology. Compare live and shard digests, exact
answers and every work/recall pair. Report model hashes separately. Differences under
different models require review and cannot excuse a deterministic failure.

For primary planning use the original 1M W1 plan b1521065…, 1,000 queries, batches
1–20 at S=1,2,4, same cadence, 18 learned candidate settings, no deletes. The original
cross-site HNSW cannot support a clean latency contrast. Rerun parts 26424124–27
also span adan, bee and elmu1 across jobs. Propose four fresh HNSW halves at S=2,4
on the CLI cluster and model with identical warm-up, grid and timing. Require author
freeze of D-CLI size 16 and comparator identity before primary jobs. No clean latency
verdict from a placement mismatch.

## Single-server streams

Same stage, pg_stream_pilot.pbs with IN, LMI_ROOT, OUT_ROOT, STREAM, ARM.
W3-20261201, W3-20261205, W4-20261201, W5-20261201 × e1,dli_best,hnsw,ivfflat.
Use four ids_val queries per W3 snapshot, rotating with its file, or four val queries
for W4/W5. Production W3 still needs mq, ids and ood panels, batches 0–19. W4/W5
need 1–20 after baseline, 4,500/22,500 random deletions per 45,000 inserts.
Shared query-ID files, holdouts, update IDs and live hashes verified by
tools/check_pg_streams.py. Query vectors for execution are read through CheckedPlan.

A9 uses the five cosine dataset keys in a9pg/PROTOCOL.md suffixed -W1 or -W2 ×
e1,dli_best,hnsw,cli,ccli. All seven validation jobs passed. Check hashes again.
Four synthetic queries with seed 20261213, no held-out query evaluation. Use actual
corpus dimension and PostgreSQL raw stored halfvec cosine with halfvec query and
d × 2^-24 tie width, checked against float64. Qdrant uses a different preprocessing
path. Pinned reference membership validation does not establish interchangeable scores.
No Euclidean or IP pilots until native decision.

Calibrate baseline and first update only. Require two membership gates, eight exact
oracle checks, named plans per knob and batch and all accounted requests. DLI and CLI
must exhaust at 2M candidates. IVF probes 1,2,4,…,256,316 including all lists,
audited against normalized halfvec inner product at exhaustion. HNSW ef 30 through
1,000 as in D-PG, no exhaustive claim. These are pilot grids, not a primary freeze.
HNSW uses pgvector construction defaults. IVF 316 differs from Qdrant's 10,000.
Require a pre-primary decision on those differences. Never choose from test outcomes.

Match explicit post-delete VACUUM (INDEX_CLEANUP ON) on both controls, also in replay.
E1/DLI retain bounded reconciliation. CLI uses TRUNCATE OFF and its reconciliation.
Log retries and elapsed cleanup separately. This matches cadence, not implementation.
Require complete plan and grid pins, late-window timings, replay-vs-continuous fixtures,
and hardware/model/assignment digests before primary authorization. Keep random HNSW
graphs and training variation explicit. Disallow test-based grid changes.

## Static gate

Stage $A10/pg-static-6dddc24, pg_static_fixture.pbs with IN, OUT_ROOT and DIM from
640,768,1024. Synthetic only, 20,000 initial rows, two 10,000-list builds at 0 and
4, exact live delta in between, matched cleanup after deletes, disjoint live membership,
named index, exhaustive native trace, independent cosine and merged top-30 membership.
The 16-list local fixture passed all three dimensions. Full primary accounting still
requires instrumented executor projection calls, exact delta cost, soft-budget handling
and grid tests. The synthetic training export uses the local temporal trainer defaults.
Check against the static training rule before primary freeze. A9 rebuilds at 0,4,…,20.
W3–5 static lifecycle needs its own mapping to PostgreSQL. No primary static claim yet.
