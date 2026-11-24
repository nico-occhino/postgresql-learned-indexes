# PostgreSQL temporal DLI planner milestone

Base `25ced350b23b39cc313f101702495ded4d6e36a3`, isolated branch
`engineering/dli-planner-20261124`. The frozen R3 source, binary, jobs and
archives are separate. Only the temporal DLI estimator changes. Ordinary
IVFFlat, HNSW, static LMI and legacy DLI keep their previous estimators.

## Estimator design and boundaries

The overlay shares the pgvector IVFFlat callback. IVFFlat estimates a
fraction of lists and HNSW estimates graph visits. The old temporal
branch used a fraction of one, charging the generic cost of the whole
index before first output. The 300K copied relation had 169,646 physical
pages, including 60,042 active sealed posting pages, 49,039 reusable pages
and 59,426 unreachable pages. Reusable and obsolete pages are not query
input.

The new branch uses a keyed index OID/file lookup under the serving
snapshot, then reads the metapage, one hierarchy page, the mutable
buffer anchor and one model chunk per active level. It follows no
posting, directory or model chains, and runs no inference while
planning. Header geometry prices router and directory pages. The
current physical slot count and budget bound the estimate of useful
work. The estimator allows whole-buffer or whole-bucket overshoot using
the largest level mean as a proxy for the final bucket. Skew can make
this proxy inaccurate. Tombstoned slots still cost physical reads and
may overstate scoring CPU. In the initial all-buffer generation the
whole buffer is charged at any budget.

Prices use PostgreSQL's tablespace random-page cost, SQL distance
operator cost, index tuple cost, model weight count as an operation
proxy, and the core unbounded sort estimate including `work_mem` spill.
All routing, scoring and sorting occur before the first TID, so a
small SQL LIMIT does not discount that startup work. The core planner
adds heap fetches and residual qual processing. Generic qualifier
selectivity is retained and can overstate full consumption. No cache
discount is applied to repeat scans or nested loops.

The relation lock protects the selected graph. The estimator persists
no separate state. Publication, rollback and REINDEX use the current
file and selector as before. VACUUM tombstones leave the physical slot
count unchanged. Cached generic plans can retain old cost assumptions
after GUC or population changes.

Sources. [PostgreSQL AM costing](https://www.postgresql.org/docs/18/index-cost-estimation.html),
[core cost code](https://github.com/postgres/postgres/blob/REL_18_6/src/backend/optimizer/path/costsize.c),
[pgvector IVFFlat source](https://github.com/pgvector/pgvector/blob/f37c13f68b57d2c3472b2214fbcff699d6d34876/src/ivfflat.c),
[pgvector HNSW source](https://github.com/pgvector/pgvector/blob/f37c13f68b57d2c3472b2214fbcff699d6d34876/src/hnsw.c).

## Disposable 300K before/after

PostgreSQL 18.6 under WSL. One real 768-dimensional SISAP23 halfvec query
chosen by the lowest live ID, 299,872 live rows (catalog estimate 299,886), cosine distance. JIT and
autovacuum were disabled for this fixture. Each ANALYZE plan follows one
execution of that statement. Costs are PostgreSQL units. Results below
use unforced scan flags with serial execution. These are single-query,
order-dependent diagnostics.

| Budget | LIMIT | Old route | New route | Total cost old → new | Execution ms old → new |
|---:|---:|---|---|---:|---:|
| 2,000 | 10 | Seq Scan + Sort | temporal_idx | 70,256 → 5,114 | 118.25 → 2.12 |
| 2,000 | 30 | Seq Scan + Sort | temporal_idx | 72,632 → 5,130 | 107.82 → 2.83 |
| 32,000 | 30 | Seq Scan + Sort | temporal_idx | 72,632 → 31,730 | 114.36 → 22.38 |
| 32,000 | 1,000 | Seq Scan + Sort | temporal_idx | 80,220 → 32,519 | 113.13 → 23.37 |
| 200,000 | 30 | Seq Scan + Sort | Seq Scan + Sort | 72,632 → 72,633 | 122.52 → 111.21 |
| Exhaustive | 30 | Seq Scan + Sort | Seq Scan + Sort | 72,632 → 72,633 | 116.42 → 119.60 |

At 32K/LIMIT 30, DLI reported 6,717 shared hits and zero reads. The
old default reported 875 hits and 59,151 reads. At 200K, forcing
DLI took 230.34 ms, versus 111.21 ms for the chosen exact path. With
default parallel-query settings restored, the old default used Gather
Merge over a parallel sequential scan in all six cases. The new default
still chose DLI in the same four cases and a parallel sequential scan
in the two high-effort cases.

Ordered IDs and scores matched for all six before/after forced DLI
controls and all six exact controls. Each new default result matched
its independently forced path. Choosing DLI can change recall. The
2K and 32K samples returned 22/30 and 29/30 exact neighbors respectively.
There is no recall guarantee from the estimator. A same-node comparison
against IVFFlat and HNSW at matched recall is outside this diagnostic.

## Verification and remaining gaps

The native and corruption suite passed 33 checks, including new
assertions for all-buffer costs, budget-sensitive published costs and
clean restart. The posting-reuse and crash suite passed 15 checks.
The release binary passed a 125K restore, three more publications and
WAL recovery. Native Windows verification remains open.

Raw JSON EXPLAIN (ANALYZE, BUFFERS, SETTINGS), result rows, probe script
and logs are preserved in the WSL directory
`/var/tmp/dli-planner-audit.udfLWrvj`. Serial before/after SHA-256 values
are `a955f36501b8e829d52a614358e685db3c56078b60e9fdb09d4e684f86e89210`
and `49d5ed9ed3b075a591099d95ad5dd4a73831986004c7804d6a2c0098b7976e8a`.
The tested release library hash is
`e1c036fcc85efcdf618b409edfd780b97f4fa561328c1aca1eecb5e3c85d8fc0`.

The costing change leaves physical reclamation unchanged. Existing
reuse covers retired sealed postings. Obsolete buffer and metadata
pages still need explicit ownership and retirement evidence. Filtered
underfill, sustained concurrent throughput and automatic maintenance
remain separate integration problems.

## Filter feasibility and rollout scope

On the same copied heap, use one query, nominal budget 32,000 and LIMIT
30. Pseudorandom membership uses a deterministic ID hash. The correlated
predicate uses distance to a separate fixed embedding as neighborhood
membership. The thresholds give 29,988 / 2,999 / 300 eligible rows. The
Float64 oracle ranks a binary export of the stored halfvec coordinates
within each exact predicate set. Its top 30 agreed with sequential SQL
on all cases. An initial attempt to join live IDs to an external corpus
failed the coordinate parity check. No results from that attempt enter
the table.

| Predicate | Selectivity | Forced DLI returned | Hits among exact top 30 |
|---|---:|---:|---:|
| None | 100% | 30 | 29 |
| ID hash | 10% | 30 | 30 |
| ID hash | 1% | 30 | 26 |
| ID hash | 0.1% | 24 | 6 |
| Correlated neighborhood | 10% | 30 | 30 |
| Correlated neighborhood | 1% | 30 | 29 |
| Correlated neighborhood | 0.1% | 30 | 6 |

Forced DLI visited 32,852 slots and scored 32,840 vectors in every
case. There were zero fallbacks. The predicate runs after the index
sort and heap visibility check, so filtering does not expand the
candidate budget. A full result count can still conceal low recall.
In the unrestricted estimator test, the default chose DLI at 0.1%
and took 141.47 ms for the hash case, versus 89.33 ms for the
separately forced exact scan in that pass.

The follow-up keeps the previous estimator for residual restrictions
and parameterized paths. In this fixture, ordinary planning selected
exact sequential search for all six selective cases, returning 30/30
oracle neighbors. It still selected DLI at 100%. Forced DLI returned
the same IDs and scored the same work in both rounds. This preserves
the previous costing behavior. It does not guarantee exact results on
every filtered plan. Iterative expansion would require tracking newly
visited buckets and preserving distance order while handling executor
rejections. It remains a separate scan-path design. The small probe is
not a throughput or latency benchmark.

## Ownership follow-up

Independent physical decoding of the stopped 300K copy reconciled all
59,426 unreachable blocks. There were 59,059 superseded buffer blocks
and 367 stale hierarchy, directory or model blocks. No sealed posting
pages lay outside active or reusable ownership. The archived 60K E1
fixture grew from 1,003 to 9,027 unreachable pages over eight further
publications. E1R grew from 1,053 to 9,477. This bounded evidence shows
the remaining growth tracks publication count on those fixtures.

A reclamation change should start with drained buffers. Enumerate the
old buffer anchor and chain under the publication locks, prove their
ownership and absence from the new graph and protected fallback, then
record an exact per-kind retirement grant in the selector transaction.
A different committed transaction may consume it under the same
generation and ownership checks, logging any rewritten page. An aborted
publication must never overwrite pages that the old selector can still
reach. Reused routers and retained levels require explicit shared-root
tracking before considering their metadata. Orphans left by aborted
allocations need separate accounting. A recovery suite must cover
retirement and reuse interruption, rollback, restart, VACUUM, old
snapshots, and repeated publication. Reuse can slow future relation
growth while still generating WAL. The prototype does not alter storage
ownership.

Raw filter outputs and physical reconciliation are archived next to
the planner captures as filtered-heap.jsonl, filtered-guard.jsonl and
ownership-physical.json. The binary heap export stays outside Git.

## Ordinary IVFFlat parallel build

The bounded reproducer used 25,000 stored halfvec(768) vectors from
the copied heap, 25 lists and two observed parallel workers. Before
the fix, CREATE INDEX raised “invalid memory alloc request size
2623286440”. A stack-allocated parallel build state passed through
InitBuildState without initializing the field the overlay added for
an imported LMI model. The assignment callback could interpret that
indeterminate pointer as a model. The shared initializer now sets
the pointer to NULL. The serial learned build still imports its model
after initialization.

The same 25K build succeeded with two observed workers after the fix.
A named IVFFlat scan returned 30 neighbors and its ID set equaled the
serial REINDEX result with all 25 lists probed. The native regression
also requires observed workers, the named one-list scan, and equality
with sequential top-30 membership. The final native and corruption
suite passed 34 checks, and the offline suite passed 30 tests. Raw
before/after build logs are ivf-parallel.log and ivf-parallel-fixed.log
in the run directory above. The final release vector.so hash is
417ea1782e63478e564f33e9f752667589103a65ad0581040a11abc34e374279.

Next bounded milestone is ownership and WAL verification for retiring
drained buffers only. Keep metadata recycling separate until retained
and shared roots can be proved. Broader planner calibration should use
held-out queries across multiple topologies and inspect both path
choice and recall. This worktree is independent of the frozen R3 campaign.
