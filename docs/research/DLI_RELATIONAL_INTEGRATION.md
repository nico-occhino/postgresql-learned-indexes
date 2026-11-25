# Temporal DLI relational integration checkpoint

This engineering worktree is separate from the frozen R3 campaign.
Qdrant comparison source is 727e0e442301cc408d5303cd9c96b734cd1b7238,
specifically dli_native_route.rs, dli_maintenance.rs,
shards/local_shard/search.rs and shards/local_shard/shard_ops.rs.
The selected native Qdrant route is dense and unfiltered. Its
maintenance is connected to the shard's native optimizer. That is
the comparison boundary for this engineering checkpoint.

| Area | PostgreSQL evidence | Remaining scope |
|---|---|---|
| Temporal index and recovery | 10.12M validated query run on prior research release. Controlled WAL/rollback, visibility and REINDEX fixtures. | Windows native testing and power-loss or replica validation. |
| Planner | Unforced plan crossover in two layouts. Twelve queries on the real 300K copy. | Topology-sensitive cost calibration, generic plan refresh and join validation. |
| Parallel IVFFlat | Verified two-worker 25K build after initializer fix, with serial neighbor agreement. | Wider platform coverage. |
| Page ownership | Typed grants for sealed postings, drained chains, anchors and obsolete metadata. Zero unclassified pages in the matched clean 60K metadata fixture. | Historical orphans need a separate ownership census and retirement policy. |
| Filtered retrieval | Conservative default planning returned exact results in the bounded selective fixtures. Forced DLI underfill and recall loss are documented. | Iterative approximate filtering is a new execution capability. The inspected native Qdrant path has the same unfiltered boundary. |
| Maintenance | Opt-in commit-ordered wakeup with periodic catch-up. Local mixed read/write run reached 59,450 live rows and 12 publications. | Externally supervised trainer, publication lock contention, repeated production-shaped tail measurements. |

## Planner follow-up

At 300K, all 12 unforced cases for each of 2K/LIMIT 10, 32K/LIMIT 30
and 32K/LIMIT 1,000 chose temporal_idx. All 12 at 200K/LIMIT 30 chose
sequential search. On the 60K controlled layout, with or without
metadata reuse, 2K/LIMIT 10 chose DLI and 32K/LIMIT 30 or 200K/LIMIT 30
chose parallel sequential search. A 0.1% ID predicate returned the
full requested count through sequential search on all six 60K cases.
The underlying filtered quality evidence with an independent oracle
is in [the planner report](DLI_PLANNER_MILESTONE.md).

A forced-generic prepared plan retained the low-budget DLI path after
changing dli.temporal_budget to 200K. DISCARD PLANS followed by an
execution at 200K selected parallel sequential search. Budget sweeps
should use freshly planned statements. Replanning all prepared
statements automatically on a budget setting change would affect
unrelated queries in the same session.

Expanding DLI after returning candidates would break strict distance
ordering if a newly visited bucket contains a closer surviving row.
Executor residual rejection is also outside the AM callback. A relaxed
candidate path with explicit SQL reranking or a separately costed
exact plan needs an explicit ordering contract before implementation.

## Commit-ordered maintenance

Extension 0.11 provides a notification trigger function. Attach it to
a table and run the existing worker under a process supervisor.

    CREATE TRIGGER temporal_wakeup AFTER INSERT OR UPDATE ON public.live
    FOR EACH STATEMENT EXECUTE FUNCTION dli_research.notify_temporal_maintenance();

    python -m native.dli.experiments.maintain_temporal public.temporal_idx \
      --listen --interval 45 --threads 2 --training-export sample

The notification contains the heap OID and is delivered after commit.
The listener registers before the initial readiness read and uses a
dedicated connection. Notifications are advisory. Timeouts restore
periodic readiness checks, and the publisher still acquires locks and
rechecks under them. The fixture observed no notification before commit
or after rollback. The first publication completed 4.73 seconds after
commit with a 45 second polling interval. A separate short run also
observed notification-driven progress. With no trigger installed, an
integration check published through the one-second polling backstop in
4.787 seconds including training. A restarted worker with a 45 second
interval published an already-committed backlog in 0.421 seconds, during
the initial readiness check. Both used isolated fixtures. The restart
test evidence is under /var/tmp/dli-worker-restart.qHlO5WrL.

Two paced 30 second query windows used one reader and subsequently one
concurrent writer with an active maintenance process. Synthetic vectors
were halfvec(128), candidate budget 8K and LIMIT 30. The final exhaustive
named scan matched exact ordered IDs. Each write transaction inserted
1,000 rows and deleted 10 after the initial 5,000.

| Metric | Read-only interval | Growing mixed interval |
|---|---:|---:|
| Queries | 2,646 | 1,578 |
| Client queries/s | 88.21 | 52.61 |
| Query p50 / p95 / p99 ms | 5.77 / 8.50 / 10.21 | 5.39 / 16.30 / 22.28 |
| Writer transactions | — | 55 |
| Writer p50 / p95 / p99 ms | — | 42.67 / 76.61 / 4,307.46 |

The mixed interval combines contention, publication and growing
population on one node. Timing is client-visible and not a capacity
or cross-engine latency comparison. The largest maintenance event
lasted 8.95 seconds and recorded 7.75 seconds of trainer wall time.
These are independent event durations without per-statement lock
attribution. They establish that the native publication can preserve
results while showing substantial write-tail risk in this architecture.

Moving training outside the write-blocking transaction requires a
source ticket that changes for writes and VACUUM, not just the serving
generation. A later short publication transaction would have to reject
a stale file, generation or sampled source and fall back to the existing
retry protocol. Qdrant's optimizer owns its own publication and
maintenance lifecycle. PostgreSQL now has commit-driven wakeup and
transactional publication while process supervision and training remain
external.

## Reproduction evidence

The final native suite passed 34 and the offline suite passed 32.
Metadata retirement and recovery evidence is in
[the storage report](DLI_DRAINED_BUFFER_REUSE.md).

Raw planner cases are /var/tmp/dli-planner-expanded.jeNiJIUX/results.json
and /var/tmp/dli-layout-plans.3YLa4UBG/plan-results.jsonl. The paced
workload script, raw latencies, worker events and summary are in
/var/tmp/dli-mixed-sustained.3xXSewvB. Summary SHA-256
4c6b914a2ed29849e012bb403a78866d5a532d7871e9b97a50c36a8e9f221c2a.

## Bounded MetaCentrum engineering verification

The PBS entry point is native/dli/experiments/run_native_engineering.pbs.
It uses a separate immutable stage and results tree for the engineering
branch, with PostgreSQL 18.6, pinned pgvector, and offline packages.
The request is one AMD node, four CPUs, 16 GiB RAM, 15 GiB SSD scratch,
and up to two hours. It verifies source and input checksums before
running 32 offline tests and the legacy, drained-chain, anchor and
metadata recovery suites with an instrumented test library. The named
concurrent and exact-result smoke runs on a separately built release
library. The job uses only disposable databases and synthetic fixtures.

The inner command passed locally with 72 recycling checks across the
four modes, a verified notification-driven publication, 160 mixed
reads, five write transactions, and an exact ordered result at 9,950
live rows. Local evidence is in /var/tmp/dli-eng-pbs-rehearse.A6ww1Z3f.
The job wrapper archives its completion status, per-mode evidence,
mixed workload result, revision and checksums. It is independent of
the primary R3 replay and does not supply an HPC performance comparison.

### Compute-node startup failure and fix

Job 25932310.pbs-m1.metacentrum.cz exited 127 after 20 seconds on
elmu1-4. The deployment checksums and 32 offline tests passed.
The legacy fixture then failed to load initdb because the nested
recycling runner replaced the parent loader path and omitted
runtime/extra-libs. The pinned bundle includes libgssapi_krb5.so.2
there. This was a launcher failure before PostgreSQL started, so
the job supplies no recovery or mixed-load measurements.

The runner now includes both bundled library directories. Its
verification uses the exact runtime tarball and binary hashes from
the failed deployment. The original archive was preserved and
checksummed independently after transfer. Its artifact manifest hash
is 310727e535942a3702815b622ddacda3a34f3b1dbd05781b15bce708c513ad5b.
Local diagnosis evidence is in /var/tmp/dli-runtime-path-retry.tYwZkHrq.

The corrected inner runner passed 32 offline tests and all 72 recycling
checks against the transferred runtime, then passed the release smoke
with 160 mixed queries, five writer transactions and exact ordered
top-30 at 9,950 live rows. The loader inspection resolved GSSAPI from
the bundle's extra-libs directory.

### Compute-node retry

Job 25932555.pbs-m1.metacentrum.cz completed on elmu1-1 in 48 seconds
with PBS exit 0. The completion marker matched the job and all 38
archived files passed SHA-256 checks on MetaCentrum and after copy to
the dated local research archive. Artifact manifest SHA-256:
4a8c0e796cead010346241760f1ec356c6cbec9b9ca46f5718a42287a6b9ff99.
The job passed 32 offline tests, 72 recycling checks and the release
concurrency smoke. The named exhaustive DLI scan matched the exact
ordered top 30 with 9,950 live rows after 160 mixed queries and five
writer transactions.

## Train outside the write-blocking transaction

A lock probe started a writer just after export on a 5,000-row
halfvec(128) fixture. PostgreSQL measured a **2.456-second** wait for the
writer's heap RowExclusiveLock. The lock log and 182 blocker samples
identified the maintenance backend's heap ShareLock. The trainer ran
for 2.368 seconds, native publication for 0.036 seconds and commit for
0.052 seconds. Export also holds the relation locks.

The worker now accepts `--unlocked-training --training-export sample`
or a `full` streaming export. It exports under the existing locks,
commits, then fits the router outside a database transaction. Before
publication it reacquires the locks and compares the index OID,
physical file, serving generation, input shape and digest of every
source vector in traversal order. Validation transfers just one row.
It retains the native locks through publication, which uses the
current posting structures. A changed source discards the model.
The continuous worker retries once then returns to its notification
and polling loop. Router reuse uses the existing native path. The
locked worker remains the default and R3 uses its pinned release.

The release fixture rejected stale work after an INSERT, a same-count
replacement with index-cleanup VACUUM, REINDEX and a competing
publisher. The mutations used a separate connection with a 500 ms
lock timeout after export committed. Fresh attempts published when
ready. A competing publisher made a redundant retry a no-op. Every
case and the opt-in worker command passed the named exhaustive top-30
test. The default worker also passed its mixed smoke.

### Paired local workload

The modes ran sequentially on one WSL machine, locked first, with
fresh databases, 30-second paced read and mixed windows, commit
notifications, and a two-second polling interval. Both completed
55 writer transactions and ended at 59,450 live rows. Both named
exhaustive scans matched the exact ordered top 30.

| Measurement | Original worker | Unlocked training |
|---|---:|---:|
| Writer p95 | 36.70 ms | 46.42 ms |
| Writer p99 | 2,442.12 ms | 60.26 ms |
| Longest writer transaction | 5,095.71 ms | 66.28 ms |
| Mixed read p99 | 17.93 ms | 15.86 ms |
| Publications during capture | 12 | 10 |
| Discarded stale training attempts | 0 | 1 |

The longest unlocked revalidation took 27.70 ms. The run shows a
smaller writer tail under this load, with different publication
progress and a higher writer p95. The digest pass still reads the
whole source under locks. Frequent writes can repeatedly invalidate
training. Larger runs need to measure lock time, discarded work,
buffer backlog and publication rate under sustained updates and VACUUM.

### Verification and evidence

Release vector.so remained at SHA-256
61aaee53adc02d0e6ff3a98b042320e0c72c4a025a1f5b12ceb8b9f5cdc3722e.
The native regression and corruption suite passed 34 checks. The
instrumented recycling suites passed 15, 17, 19 and 21 checks. The 32
offline tests passed. An initial recycling run used the release
library and stopped at its first fault assertion. The verified rerun
used the instrumented library. The first VACUUM fixture dropped below
5,000 entries. The final test keeps cardinality fixed and checks both
stale rejection and a successful retry.

Run `python -m native.dli.tests.unlocked_training` with the research
Python environment and a fresh private PostgreSQL socket. The lock
attribution, worker checks and paired workload evidence are in
`/var/tmp/dli-lock-attribution.gWCgIPFH`,
`/var/tmp/dli-unlocked-final.50bTC95P` and
`/var/tmp/dli-unlocked-sustained.rqdQm8JC`. Paired evidence manifest
SHA-256 is 5a6dd011c56c1264f2c749400f61d9d5e2caceb0a5d4c20f109260f35ab96045.
