# Task 4.3 memory and distribution: CLI/C-CLI engineering

Status: **engineering started; no new measurements or submissions**. The author requested memory and distributed engineering alongside the existing F-PG work, and explicitly requested CLI and C-CLI in the experiments. This supersedes the earlier single-engineering-track order for preparation only; it does not freeze a scientific design, authorise primary rows before freeze, or reopen the exhausted runtime build automatically.

## Explicit arms

| Study | Arms to prepare | Native and scientific requirements |
| --- | --- | --- |
| Memory | E1, DLI-best, IVFFlat, HNSW, CLI, C-CLI | Separate per-arm database snapshot; measured B and F; identical stored halfvec vectors, shared W1 plan and gold |
| Distribution | DLI-best, HNSW, CLI, C-CLI | One database per node, splitmix64(id) modulo S, S=1/2/4, local top-30 merged by cosine distance then ID; summed per-request work |
| Filtering | Preserve current four-arm rehearsal; prepare CLI and C-CLI extension before author freeze | Apply the same approved cap/rerank policy only after the combined runtime and CLI-specific gates pass; do not silently add decisions to existing families |

CLI and C-CLI use shared b_max=500. CLI uses the frozen v3 MLP/replay trainer; C-CLI uses the centroid addendum and no MLP/replay. The arm registry distinguishes model kind, method and side relations. Additional comparisons and multiplicity for the CLI/C-CLI arms remain draft, to be fixed before primary data with the author. Existing D-PG core Family D is not silently enlarged or relabelled. No validation grid is selected here.

## Memory engineering implemented

`task43_memory_snapshot.py` reads an explicitly supplied, independently identified job cgroup. It supports v1 charged memory/cache/RSS and memory+swap limits, and v2 memory/anonymous/file-cache/swap counters. Missing optional telemetry remains null. Cap admission rejects an absent/mismatched total limit; v2 requires swap disabled for the total-cap contract. Major faults remain counts, never bytes read. This reader does **not** prove enforcement or page-cache charging: the base allocation must still measure those with controlled allocation/read tests.

`task43_relation_inventory.py` reports heap table bytes excluding indexes, actual index relation totals and CLI's `cli_research.generations` selector relation separately. CLI side-state attribution requires a database dedicated to that arm, because the selector relation is shared within a database. This avoids claiming the selector is index-local and avoids including heap index space twice. Relation totals are not the filesystem F and not RAM.

Still required: implement the idle-base B measurement with fixed shared_buffers=256 MiB, work_mem=4 MiB, maintenance_work_mem=256 MiB; verify the exact job cgroup and limit; prove cache charging and memory+swap enforcement; validate clean stopped snapshots and define filesystem F consistently excluding WAL; compute exact ceil-MiB(B+fF), f=1/0.5/0.25, and reject unsafe or over-limit caps. Then freeze M-PG before capped evaluations. Six arms imply up to six full builds and 18 capped evaluations, plus base/proof jobs and any necessary windows; durations remain unmeasured.

## Distributed engineering implemented

`task43_shard_query.py` now recognises CLI and C-CLI through `cli.search_budget`, `cli.trace_search` and the existing native CLI trace. The final `scored` field is the visible stored-vector work; the generation ID, router logits and bucket counts are not point-score counts. The coordinator retains per-shard index/executor components and rejects inconsistent sums. Offline two-shard tests for both model kinds verify this contract, stable-ID ownership and top-result merging. They do **not** prove that SQL uses the CLI index.

Still required: build a runtime that contains both native DLI-best and the CLI AM without weakening either source profile; verify both CLC1 centroid and LMI1 model publication; connect CLI initial training and maintenance to shared-plan shard-local streams; verify model/ID/bucket census per shard and global live-ID union; expose actual named SQL scans through TCP; start/stop one PostgreSQL server per PBS node and complete the two-node parity gate. Each node finds its own scratch, ports derive from the job ID, and every server must stop via a separate script before hashing. CLI must train/maintain on the actual shard's live vectors and archive those manifests; no model is assumed transferable across a different shard topology.

**Update, 6 December 2026 (superseded statement).** The sentence that stood here ("the current pinned combined DLI-best overlay predates the native CLI AM and does not provide it") is out of date: the cluster-built runtime of batch build 26336463 contains both native DLI-best and the CLI AM, and smoke 26336500 passed CLI generation-2 DEDRIFT and C-CLI generation-3 publication on it. No native CLI/C-CLI memory or distributed result is claimed yet. Four arms across S=1/2/4 imply up to 12 main jobs before window splitting; every node requests 8 CPUs/96 GB and every window is <=24 h. The 20 December D-PG feasibility stop date and January results freeze remain unchanged.

## Verified at this checkpoint

19 focused offline tests passed: cgroup v1/v2 parsing and cap rejection, CLI work trace identity/rejection, two-shard CLI/C-CLI fan-out accounting, relation/selector ownership, existing memory rounding and process-I/O identity checks. No native or multi-node test ran for these additions. No memory B, F, cap, recall, latency or scale measurement is invented.

## Shared runtime stop

The separately authorised additional build 26333986 exited 2 after 25 seconds. Configuration passed and Bison generation now succeeds, but PostgreSQL's Perl generators cannot locate File::Compare and FindBin in the relocated toolchain. This is another toolchain data-path issue. The one-job author exception is exhausted; no further build is submitted. The failure and affected log are preserved. Reopening that build stage requires an author decision. Independent memory/distribution preparation proceeds as requested, but compute gates remain blocked on a verified runtime with the required AMs.

## Distributed scratch regression

The recent PBS jobs expose `job_<number>.pbs-m1` scratch directories, while the older node helper accepted only `job_<number>`. The helper now accepts exact numeric, short-server and full-server forms derived from the supplied PBS job ID, checks that the resolved directory remains within that node's user scratch root, and fails if multiple different directories match. It never uses another node's SCRATCHDIR or a prefix glob. The new regression exercises the observed short-server form and ambiguity rejection. Fifteen bootstrap/node/worker tests passed, including the existing bare-environment and log-freshness checks. Together with the 19 memory/accounting tests above, 34 focused tests passed across the two suites. No native multi-node run was performed.

## D-PG two-node driver implemented, 6 December 2026

The items listed as still required above are now implemented, except the cluster gate itself:

- `task43_dpg.py` (coordinator): one database per arm on every shard; the shared plan is validated once
  (`PlanReplay`, S shards) and each shard gets its own slice (`ShardView`, checked against the plan's per-shard u64
  ledger). DLI-best uses the existing `TemporalBatch` per shard; HNSW the existing `BatchApply`; CLI and C-CLI a new
  `CliShard` that builds at batch 0 and maintains later batches with the frozen trainer on that shard's own live
  vectors (b_max 500), publishing through `cli_research.maintenance_publish` and checking census, untouched assignments
  and generation. After every batch: each shard's heap equals its ledger and the union equals the plan's live set.
- Known answer (PostgreSQL G1): global gold and ties over the union of shards from verified sequential plans on every
  shard, each shard's own local exact top 30, and an independent float64 computation on the raw float16 rows that must
  agree (each gold inside the other's tie set). At the exhaustive knob (DLI-best, CLI, C-CLI: 2,000,000) the merged
  result must contain the global G1 and each shard's reply its local exact top 30; HNSW coverage is measured
  (amendment of 6 December 2026). Named plans are audited on every shard for every knob (first query of each
  evaluated snapshot); every request also requires exactly one native scan trace on every shard, and per-shard
  index + executor work must reconcile with the merged sum.
- Cluster glue: `task43_dpg.pbs` (S nodes, `place=scatter`, per node 8 CPUs/96 GB), `task43_dpg_launch.py` (host
  Python: allocation check, address resolution, one pbsdsh server task per host, ready wait, always STOP and require
  every node's clean-stop record), `task43_dpg_node.sh` (host side: own scratch and job-derived port via
  `task43_node_resources.py`), `task43_dpg_server.sh` (container: runtime admission, initdb, SCRAM password auth for
  the `task43` role from the allocated nodes' addresses only, stop through `task43_stop_postgres.sh`),
  `task43_dpg_coordinator.sh` and `make_dpg_config.py` (gate config: 100K W1 validation plan, all 21 batches,
  64 validation queries at snapshots 0, 10, 20; F-PG grids, CLI provisional). The PBS script checks that every staged
  script equals its copy in the sealed source archive and hashes outputs only after every server has stopped; the
  per-job password is removed before hashing. The old `task43_distributed_2n_draft.pbs` (which called drivers that
  never existed) is removed.

Verified locally (engineering, not measurement): 9 new unit tests; two local PostgreSQL 18.6 shards over TCP with
SCRAM, all four arms, batches 0–1, every gate exercised and passed; and the full launch path on the sealed cluster
runtime (`runtime.tar.gz` of build 26336463) with `pbsdsh` and `singularity` replaced by local stand-ins (bubblewrap
with the same bind mounts): node probe, runtime admission, server start, coordinator gates, STOP, clean stop record.
The address restriction was seen to reject a connection from an address outside the allocation. Not yet verified:
real pbsdsh on two hosts with PostgreSQL, the container image itself, and walltime at full length.


## M-PG plan and cgroup probe, 6 December 2026

M-PG mirrors Qdrant's A10.2/A14.2 design, step by step, each behind its own gate:

1. **Cgroup probe** (`task43_cgroup_probe.{py,pbs}`, 1 CPU, 2 GB, 15 min, no research data): the job's memory cgroup
   (v1 or v2) carries a limit equal to the request; page cache read through the job is charged and reclaimed inside
   it; an anonymous allocation past it is killed. It also shows whether an overrun kills only the offending process
   or the whole job (the partial record is written before the allocation step). Locally under a 512 MiB systemd
   scope (cgroup v2, swap 0): limit read correctly, file cache rose to 486 MiB with charged memory held at the limit,
   the allocating child was killed (SIGKILL) at 448 MiB; with systemd's default OOM policy the whole scope was
   stopped instead and the partial record survived. Cluster behaviour is unmeasured until the probe runs.
2. **Build jobs** (96 GB, one per arm: E1, DLI-best, IVFFlat, HNSW, CLI, C-CLI): replay the 1M W1 plan to batch 20
   on one server (the D-PG coordinator with S=1), evaluate the test panel at batch 20 over the arm's grid (the knob is
   the smallest grid point with mean G1 recall >= 0.90, as A10.2), stop the server cleanly and archive the stopped
   data directory. **F** = that snapshot's file bytes without `pg_wal`.
3. **Base job** (100K smoke plan, validation panel, full memory): **B** = the largest peak charged memory of the
   evaluation (server processes plus client) over the arms, with the fixed settings shared_buffers 256 MiB,
   work_mem 4 MiB, maintenance_work_mem 256 MiB, effective_cache_size 1 GiB. B and the budgets ceil_MiB(B + f·F),
   f = 1, 0.5, 0.25, go into a dated note before any capped job.
4. **Capped evaluations** (18): restore the snapshot to scratch, evict it (`posix_fadvise(DONTNEED)`), start the
   server under the PBS memory limit = budget, three passes at the knob (1 cold, 3 warm), recall, p50/p95, major
   faults, read bytes; consistency gate = every query's recall equals the build's.
**Step 2 implemented** (same day): `MODE=mpg-build` of `task43_dpg.pbs` (S = 1) runs one arm (E1, DLI-best, IVFFlat with lists 316, HNSW, CLI, C-CLI) on the 1M W1 plan with the registered memory settings (`server.conf`, only those four keys accepted), evaluates the test panel at batch 20, and after the clean stop records F (file bytes without `pg_wal`, per-file list kept) and archives the stopped data directory with its SHA-256. The unfiltered 1M plan has no payloads; the unused payload columns hold zeros (same table schema as F-PG). Local checks: E1 and IVFFlat over two TCP shards pass every gate; the sandboxed launch path in build mode applied the four settings, passed the gates, stopped cleanly and wrote F and the archive. Steps 3–4 (B and capped evaluation) are not implemented; the probe's outcome decides how B is read.

**Cgroup probe 26348582: PASS** (eluo1-2, AMD EPYC 9474F; job SHA256SUMS verified). Cgroup **v1**, job cgroup
`memory:/pbs_jobs.service/jobid/<job>`: memory limit = memory+swap limit = 2,147,483,648 bytes = the request. Reading a
3 GiB file raised file cache to 2,112,098,304 bytes while charged memory peaked at 2,147,442,688 (at the limit):
page cache is charged and reclaimed inside the cap. An anonymous allocation past the cap was killed (SIGKILL) at
2,080,374,784 bytes; only the offending process died, the job continued. M-PG caps are therefore enforceable as PBS
memory limits; B is read from the v1 counters.

## M-PG step 3 (B) and the evaluation job implemented, 7 December 2026

- **Base builds** (`task43_dpg.pbs MODE=mpg-base`, S = 1, one arm per job): the 100K smoke W1 plan, validation panel
  at batch 20, IVFFlat lists 100, registered memory settings, snapshot and F after the clean stop.
- **Knob** (`run_memory_eval.knob_at`): the smallest grid point whose mean G1 recall at the last batch is >= 0.90,
  compared exactly in integers (C1).
- **Evaluation job** (`task43_mpg_eval.pbs` + `task43_mpg_eval.sh` + `run_memory_eval.py`): verifies the build's
  SHA256SUMS and the snapshot hash, restores the snapshot to node-local scratch, evicts it (and the archive) with
  `posix_fadvise(DONTNEED)`, starts the server with the snapshot's own settings, runs three passes at the knob
  (pass 1 cold, pass 3 warm), stops the server cleanly before hashing. Per pass: mean G1 recall against the build's
  PostgreSQL oracle, client p50/p95, server-process major faults and read bytes, and the job cgroup's peaks sampled at
  10 Hz (charged; anonymous + shared memory; page cache). Gates: every query's hits equal the build's at the knob; a
  capped job's cgroup limit equals its budget (`EXPECT_LIMIT`); the cgroup must report shared memory.
- **B** = the largest peak anonymous + shared memory over the six arms' full-memory evaluations of the 100K base
  snapshots (server processes, shared_buffers and client; file page cache excluded, since f·F is the cache share).
  B and the 18 budgets go into a dated note before any capped job.
- **Local check** (DLI-best, 14,500-row snapshot, 8 queries, F = 104,564,018 bytes, cgroup v2 scope): full memory:
  settings as registered, consistency 24 of 24, pass 1 read 18.7 MB, passes 2–3 read 0, anonymous + shared peak
  84.9 MB; capped at ceil_MiB(B + 0.25F) = 111,149,056 bytes: the limit verified, charged memory held under it, page
  cache 18–41 MB, recall identical. Major faults are 0 in both: PostgreSQL reads with `read()`, so read bytes, not
  faults, carry the I/O (both are reported).

## M-PG base builds, 7 December 2026: five pass, IVFFlat stops on the exhaustive gate

Jobs 26364623–28 (stage `mpg-5b8dd22`). **E1, DLI-best, HNSW, CLI, C-CLI: exit 0**, every gate exercised and passed
(21 membership checks, 64 independent-oracle agreements, and for the exhaustive arms 64 merged and 64 per-shard
known answers at batch 20), clean stop, F and snapshot written: F = 593,241,403 (E1), 651,748,668 (DLI-best),
401,605,014 (HNSW), 240,500,909 (CLI), 253,051,053 (C-CLI) bytes; archives 1.67 GB, 1.73 GB, 0.82 GB, 0.46 GB,
0.47 GB.

**IVFFlat (26364625): stopped**, "exhaustive merged result misses the global G1": batch 20, validation query 1,
probes 100 = lists, 100,000 index scores (every live row), 29 of 30. Reproduced locally on the same sealed runtime.
**Cause, shown with PostgreSQL's own functions:** pgvector's IVFFlat `halfvec_cosine_ops` ranks by its support
function 1, `halfvec_negative_inner_product`, between `l2_normalize`d halfvecs (stored normalised in float16, so a
stored norm is off 1 by up to ~5e-4: 0.99952 for id 16690, 1.000029 for 57904). Under that measure 57904
(−0.685966015) precedes 16690 (−0.685953319); under `<=>` on the raw halfvec (the PostgreSQL G1) 16690 (0.313855249)
precedes 57904 (0.314019183), a gap of 1.6e-4, larger than the tie tolerance 4.58e-5. IVFFlat at probes = lists is
exact in its own representation, not in the G1's. F-PG is unaffected: it reranks every candidate exactly before
choosing the top 30. HNSW uses the same operator family but is not gated (never exhaustive). No setting was changed;
the decision is the author's.

**Author decision (same day):** IVFFlat's M-PG exhaustive gate is applied in its own measure (`task43_dpg.ivf_own_top`:
exact top 30 by `-inner_product(l2_normalize(embedding), l2_normalize(q))` over sequential plans, ties within the
same tolerance); G1 recall recorded, not gated. E1 and IVFFlat are restricted to S = 1 (M-PG arms). Local rerun of
the reproduction on the sealed runtime: all gates pass; query 1 at probes 100 has G1 recall 29/30, as measured.
The IVFFlat base build is rerun under the amended gate (rerun of 26364625).


**IVFFlat rebuild 26365951: PASS** (own-measure exhaustive gate 64/64 at batch 20; all other gates). All six base
snapshots now exist.

**Full-memory evaluations 26365956–60: FAILED at start-up, no measurement taken.** The evaluation job did not bind the
research storage into the container, so the build configs' `/research/...` plan path was missing
(`FileNotFoundError`). The local test had run outside the container with real paths. Fix: `task43_mpg_eval.pbs`
requires `LMI_ROOT` and binds it read-only at `/research`. The six evaluations (five reruns and IVFFlat's first) are
resubmitted from a new stage and recorded as reruns.
