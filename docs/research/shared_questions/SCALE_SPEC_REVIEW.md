# PostgreSQL review of the shared Q10 and Q11 draft

2026-11-27. Review against the pinned Qdrant draft. The replacements below
are proposals for cross-engine agreement. Q10 and Q11 remain unfrozen.
No database benchmark was run. The shard check reconstructs existing input
membership, and P0 exercises only infrastructure.

## Pinned sources

| Repository | File | Commit | SHA-256 |
|---|---|---|---|
| Qdrant | `research/dli/uniform/SCALE_SHARED_SPEC.md` | `1f323a3c606690832684f5a77414d4c45c56a57f` | `86b4260b38a94086acfb37547cb2430baed6b2e0b88b5f157d45779685e833c7` |
| Qdrant | `lib/segment/src/index/lmi_index/postings.rs` | `1f323a3c606690832684f5a77414d4c45c56a57f` | `6c2c33d07ed135b7e7d6d29b352b72a28db60e704a0a00ad50bea4b2ddce374d` |
| PostgreSQL worktree | `docs/research/STATUS.md` | `5f86dda7b9c10739adb4c71febac9c40d2c768fe` | `bac95e25a58b3821ce59d39b2ea955ba33e534452cc39cf5f31e84f77340ecdc` |
| PostgreSQL worktree | `docs/research/r3_replication/PREREGISTRATION_R3_REPLICATION.md` | `5f86dda7b9c10739adb4c71febac9c40d2c768fe` | `d425726aa81d4b40da707b60c78d20d48ee16db769194e87931c512525f72f7b` |
| PostgreSQL worktree | `docs/research/R3_INSERT_ONLY_RESULTS.md` | `5f86dda7b9c10739adb4c71febac9c40d2c768fe` | `3673aa6365d4205f21d271a15cb61125df216a2bb6252acf0db3e83ddd88cfb7` |
| PostgreSQL worktree | `docs/research/dli_10m/DLI_10M_SAME_NODE_PROJECTION_1M.md` | `5f86dda7b9c10739adb4c71febac9c40d2c768fe` | `3045f1f8d4fc66e7ab67d871fc2a4eb238a137f8d7113cc6ce07bc29504766fb` |
| PostgreSQL worktree | `native/dli/experiments/r3_validation.py` | `5f86dda7b9c10739adb4c71febac9c40d2c768fe` | `1dd5953c293748e5de257eb2ccf7d4efa7207315c44f9ad046bd26d92bc94b00` |
| PostgreSQL worktree | `native/dli/train_router.py` | `5f86dda7b9c10739adb4c71febac9c40d2c768fe` | `fb0e5065b19dc99376249d5c678295e4b144e821b4ecda352ebfd839c810ef59` |
| PostgreSQL worktree | `native/dli/temporal_policy.py` | `5f86dda7b9c10739adb4c71febac9c40d2c768fe` | `47f23f81687cc4b46e2ff7614f22d6418ff7a2fb6a9459f40b9bbed5b7952583` |
| pgvector | `src/hnsw.h` | `f37c13f68b57d2c3472b2214fbcff699d6d34876` | `c57af43d484ac0406bee00a7092f655f53c4b14f05f76c3a289baa34bdaf9647` |
| pgvector | `src/hnswbuild.c` | `f37c13f68b57d2c3472b2214fbcff699d6d34876` | `7f2564af813a06775a22e89d106a1e83ff1e951ea834fb16f93a35ab399f57fa` |
| PostgreSQL worktree | `native/dli/experiments/scale_shards.py` | `59ff7c3ea250b9f3e3c81f6dd45dab0b51d1ada9` | `9dfd5bb2e6213404945b07a5034fefe3a2e5cbddbbf84bbd557fc84610ed6e51` |
| PostgreSQL worktree | `native/dli/experiments/scale_shard_membership.json` | `59ff7c3ea250b9f3e3c81f6dd45dab0b51d1ada9` | `563f6297fbe3a724c7f648ba2957dab124afa2c7803b49003642a26990c578c2` |
| PostgreSQL worktree | `native/dli/experiments/scale_preflight.py` | `59ff7c3ea250b9f3e3c81f6dd45dab0b51d1ada9` | `c5ae0e74eb5133c9edd8868b19007aa2347320d94b39ef4cc60301781e3b5c74` |
| PostgreSQL worktree | `native/dli/experiments/run_scale_preflight.pbs` (submitted) | `59ff7c3ea250b9f3e3c81f6dd45dab0b51d1ada9` | `174afacbd4260d7e3c2811201fc719ff5167a42052a634a19e662f9507c61066` |
| PostgreSQL worktree | `native/dli/experiments/run_scale_preflight.pbs` (archive fix, local test only) | `a2475886a3eaac76775ad4e7fe0d3ffc4c7e8313` | `b4c9b432fd15b97659747877bb1d4876ef731f7e9cc75e9e624cc61bdf2fea20` |

PBS artifacts have no Git commit of their own. The I1 inputs came from
accepted R3 job `25998622.pbs-m1`, freeze revision
`c6dbf0cf92b1c69460f513c902035f73725c0818`. The artifact manifest SHA-256
is `86b1a8f5b248ace3fae50231181c8d4cf1bc743c7db786ee3a4833e35683c91f`.
Its `plan/plan.json` SHA-256 is
`49cbbd6baa9ae6f74e1cf030257788ee9bfe09fbe0706b322eff3646da0dc058`.
All plan entries in that manifest were verified locally.

## Section decisions and exact proposed replacements

“Replace” identifies the draft text being revised. Text in the blockquotes is the proposed spec wording.

### P0 — AMEND

Replace P0 in full.

> Use one short one-node job per engine for P0.1–P0.3. This job must show the effective job-level cgroup-v2 `memory.max` equals PBS `mem=`. On node-local disk, scan a private file of 125% of the cap. Observe a rise in disk cache bytes (`file − shmem`), a rise in `memory.events:max` during the scan and no OOM or increase in swap. Record exact peak where available and samples at ≥1 Hz otherwise. Record `memory.current`, `memory.stat` (anon, file, shmem, file_mapped), memory PSI, `io.stat` read/write bytes and process major-page faults. Flush the private file and use `posix_fadvise(POSIX_FADV_DONTNEED)` to demonstrate a drop in charged disk cache without root. Preserve exact observations and separate failed or unavailable checks.
>
> For Q11, one separate short `select=2` job per engine may test bidirectional TCP on the intended internal listener port and read interface counters on both nodes. Probe TCP without an engine workload. Report this as reachability evidence. Verify the actual engine handshake before admitting future Q11 runs.
>
> Label both jobs `preflight`. If P0.1 fails, stop and return the design to the author. Run no further P0 or benchmark jobs without a new decision. If another check fails, treat the affected measurement as blocked. Do not substitute a scheduler RSS report for cgroup enforcement.

**Reason.** One allocation cannot establish both node-local memory accounting and communication across nodes. Shared memory is part of cgroup `file` and a decline in it does not demonstrate evictable disk cache. An observable limit is necessary to attribute differences to hard memory pressure.

### Q10 §1.1 — ACCEPT

Matched recall and tail degradation answer distinct questions. Treat latency degradation as a within-engine contrast.

### Q10 §1.2 — ACCEPT

Use full I1 replay. `val` sets the knob. `test` is the held-out measurement cohort. PostgreSQL gold is stored `halfvec(768)` cosine with deterministic ID ordering.

### Q10 §1.3 — AMEND

Replace the PostgreSQL arm bullet.

> **PostgreSQL.** E1 uses the R3 temporal budget grid from 1K through 320K, including 50K. IVFFlat uses 100 fixed lists trained on the initial plan load, then incremental inserts, and probes {1, 2, 4, 8, 16, 32, 64, 96}. HNSW uses the pgvector construction defaults m = 16 and ef_construction = 64. Its runtime default is ef_search = 40. Sweep ef_search {30, 40, 80, 120, 200, 400, 800, 1000}. Both controls use `halfvec_cosine_ops` and iterative scans off. Require the named index scan on every tested knob and recheck any underfilled result. A curve that fails to attain the target stays unbracketed.

**Reason.** The PostgreSQL IVFFlat arm inherits R3's fixed centroid protocol. Its 96-probe ceiling leaves room above R3's grid while avoiding the all-lists exact corner. HNSW's graph and query defaults are separate. Searching at ef = 30 is required to capture the cheapest setting eligible for top-30.

### Q10 §1.4 — AMEND

Replace the PostgreSQL storage bullet.

> **PostgreSQL.** Use `shared_buffers = 512MB`, `work_mem = 16MB`, `maintenance_work_mem = 512MB`, and `effective_cache_size = 2GB` in all primary Q10 runs, independent of limit. Disable explicit huge pages, JIT, parallel query and parallel index maintenance in these controlled runs. Set `track_io_timing = on` consistently and record session settings and execution plans. Report PostgreSQL shared-buffer and kernel-page-cache state separately. The calibration companion in §1.9 changes its session's maintenance memory only.

**Reason.** The shared arena is large enough to exercise real PostgreSQL buffering while keeping the baseline floor below an approximately few-GiB footprint. Query and maintenance limits bound transient allocations while preserving scope for tighter caps. `effective_cache_size` is a fixed planner estimate and allocates no memory. Serial build matches the established R3 control, and disabling explicit huge pages avoids an accounting dependency.

### Q10 §1.5 — AMEND

Replace §1.5 in full.

> Use one arm per job, 8 requested CPUs, node-local SSD and query concurrency 1. Use matched hardware and a recorded cache protocol. Measure build/maintenance (Phase B) and serving (Phase S) separately. Phase B replays I1 and flushes at the final snapshot. Its failures or OOMs remain Phase B outcomes. Phase S uses verified, byte-identical copies of the arm's own quiescent U index and heap artifacts. Verify their checksums before starting the engine, then perform the same initialization in each job. A failed low-limit build does not remove that arm's serving measurement. Use separate allocations for independent phases when isolation, cache ownership or the limit cannot be verified.
>
> In Phase S calibration U (96 GiB), record F = anon + file after one warm pass and select the smallest measured knob meeting mean validation Recall@30 ≥ 0.90. Freeze it before limited runs. Report the fixed 96/64/32 GiB grid. Use `A = anon + shmem` and `C = max(0, file − shmem)` at the same U snapshot. For the relative serving grid, set `H = max(256 MiB, peak-positive(memory.current − anon − file))` over the U warm-up and serving passes. Use `L(r) = round_up(A + H + r × C)` with r in {0.5, 0.25}, to the resolution supported by PBS and its verified controller. Record A, C, H and actual limits. Report coincident points once. If scheduler constraints or the measured floor eliminate useful sub-footprint points, report this and ask the author before changing the design.
>
> Warm serving uses one discarded pass followed by five measured repetitions. For the descriptive cold variant, PostgreSQL cleanly stops and restarts the instance for each repetition to reset shared buffers, with a targeted eviction of clean heap/index relation segments after shutdown. Qdrant releases active mappings before its targeted eviction. Both verify near-baseline cache residency immediately before the measured pass, and repeat the same startup protocol. Report it as a cold-start panel pass that warms during the repetition. Omit the cold arm if effective eviction cannot be shown.

**Reason.** The relative-grid idea is meaningful for PostgreSQL, but `anon` alone misses shared buffers ordinarily charged as shmem, and the unconditional 4 GiB floor can exceed the warm footprint. The headroom term accounts for measured kernel overhead without treating it as reclaimable file cache. Identical serving copies control physical layout and HNSW build randomness. PostgreSQL's own buffers can retain cached relation pages after filesystem eviction. Cold-start latency and cold-per-query latency are different estimands.

### Q10 §1.6 — AMEND

Replace §1.6 in full.

> Report per arm, phase and limit the observed build time and, for serving, held-out Recall@30 at k* and the full curve on U. Compute p50/p95/p99 over each query's median of five timed repetitions. Preserve raw query repetitions. Report memory peak, anon, shmem, disk cache, PSI, I/O and major faults with phase delimitation. Report failed builds and serving OOMs as outcomes without retrying.
>
> Count actual query-to-data-vector distance evaluations, including repeated evaluations, excluding router centroids and graph navigation metadata. Separate candidate scoring from final exact reranking and report their sum where both are used. Collect work in separate untimed traces. The PostgreSQL DLI trace reports candidate scoring, but published PostgreSQL IVFFlat and HNSW controls do not supply equivalent counters. Such work is unavailable until instrumented counters pass a known-answer and a timed/untimed result-agreement gate. Report unavailable work explicitly. Never infer it from probes, ef_search, buffers, rows returned or ANN graph visits.

**Reason.** The pinned R3 results measure real control latency and recall and do not claim control work counts. A probe, a page hit and a distance evaluation have different meanings.

### Q10 §1.7 — AMEND

Replace §1.7 in full.

> At the same knob on copies of the identical U artifact, compare returned IDs and scores against U per query. Classify boundary ties under §0. When a validated work counter is available, require candidate work invariance as well. Verify the intended index plan. The recorded effective `memory.max` must equal the requested limit. Require exact peak ≤ limit when `memory.peak` exists, otherwise label the check as a sampled maximum, with at least 1 Hz reporting. Record any OOM events and any observed swap growth. Run an independent exact scan of the identical final heap, with the ANN path disabled and deterministic ID ordering, to validate stored-representation gold. Exclude exact audits from measured ANN passes and reset cache state before timing.

**Reason.** The exact oracle is a heap scan in PostgreSQL, not an exhaustive ANN invocation. Reusing a physically identical serving artifact avoids treating graph randomness as a memory-induced correctness change.

### Q10 §1.8 — ACCEPT

Accept the proposed 1.5× p95 threshold for author freeze. It is an operational tolerance on matched-recall serving. Report the smallest **tested** passing point, the paired query bootstrap CI and the p99 ratio. A missing passing point remains unobserved. Report U's absolute p95 separately within each engine.

### Q10 §1.9 — AMEND

Replace the PostgreSQL calibration and learned-router bullets. Keep the Qdrant HNSW companion.

> **PostgreSQL HNSW build calibration.** Use exactly 1M and 2M points, the first N verified rows of the same SISAP23 source in canonical row order, shared with the Qdrant HNSW companion. This is a build diagnostic and does not change I1 or any query panel. Use the default pgvector HNSW graph and serial builds. Compare session-level `maintenance_work_mem` = 256MB and 2GB at both sizes. Record elapsed time, peak memory, WAL and I/O, and the tuple count and phase time at the “graph no longer fits” notice. If a setup never emits that notice report the transition as unobserved. Compare pre/post rates only when the transition and their denominators are observed.
>
> **Learned-router training memory (Qdrant-only).** Run the proposed `QDRANT_LMI_SAMPLE_BUDGET_BYTES` sweep in Qdrant. PostgreSQL's sample target is a row-count policy, `min(population, max(100000, 40 × buckets))`. The tested trainer has no equivalent configurable byte cap. PostgreSQL does not mirror that sweep.

**Reason.** 2M doubles the deterministic prefix while remaining well below full scale. The 256 MiB and 2 GiB settings are intended to separate earlier disk insertion from later transition or full in-memory construction. Transition outcomes are empirical. The router sample rule is a different mechanism from bounding bytes.

### Q11 §2.1 — ACCEPT

D1 isolates the partitioned search relative to D0. D2 compares placements at a fixed shard design. Report each engine's implementation scope.

### Q11 §2.2 — AMEND

Replace the PostgreSQL mapping bullet. Keep the exact splitmix64 definition and the membership gate.

> **PostgreSQL mapping.** Use four independent PostgreSQL instances with the DLI/pgvector extensions. A coordinator with four persistent connections dispatches one parameterized request per shard concurrently. Time from client send through merged response and record each shard duration and merge-only duration. On each shard, select the top-30 candidate IDs through a verified native ANN index plan, then compute canonical stored-`halfvec` cosine distance on that shortlist. Send canonical distance and global ID to the coordinator. Merge using ascending (distance, global u64 ID), preserving full transmitted distance precision. Reject duplicate IDs, non-finite distances, missing shards and unexpected short results. Use exact SQL ordered by (stored cosine distance, ID) on every shard for the known-answer comparison. The ANN path first uses native ordering to retain the index plan. If the ANN candidate boundary contains more tied points than the native shortlist returned, classify it separately. Coordinator ordering cannot recover an omitted ID.
>
> Capture a query-scoped work trace on each shard using the same knob and shortlist policy, outside timed runs. Count data-vector scoring and shortlist rescoring separately and sum them over shards. The coordinator only compares scores. Report raw per-shard counts, their sum and maximum. Where an arm lacks a validated counter, apply §1.6's unavailable-work rule.

**Reason.** Secondary SQL ordering at the scan stage can change the query plan. pgvector and native DLI may rank using different internal kernels. Canonical reranking gives a common merge score without claiming globally exact ANN membership. The coordinator is an application component over ordinary PostgreSQL instances.

### Q11 §2.3 — AMEND

Replace §2.3 in full.

> **D0.** Reuse the single-shard Q10 U artifacts and curves. Include the 50K E1 budget and report Recall@30 at 50K actual work only when directly observed or bracketed in the measured curve.
>
> **D1.** Sweep identical per-shard knobs across the four shards colocated on one node. For E1 include the nominal 12.5K per-shard setting to make 50K aggregate nominal budget. Keep actual scored vectors separate. Record merged recall, sum and maximum shard work and W@0.90 where available.
>
> **D2.** Place the same four checked shard artifacts across 1, 2 and 4 nodes. Total CPU and memory allocations are 8 CPUs and 96 GiB, split evenly across nodes (8/96, 4/48, 2/24 per node). Preserve the same per-shard engine settings. Run the coordinator on the first allocated node within its resource budget, and place the client there for this comparison. Use the smallest *measured* D1 knob attaining 0.90 recall on validation, then hold it fixed across placements and evaluate test queries. When no measured knob attains 0.90, omit that arm's matched-recall D2 comparison. Require the same merged result and work accounting on identical artifacts before timing. Record end-to-end p50/p95/p99, interface and connection-level network bytes separately where available, slowest shard time and coordinator merge time. Report background interface traffic, transport used and shard/network affinity.

**Reason.** W@0.90 interpolation cannot choose a real execution knob. The same artifact controls graph changes and the same total allocation includes the coordinator. Engine-specific connection behavior and process layouts remain visible.

### Q11 §2.4 — AMEND

Replace §2.4 in full.

> Verify matching shard membership hashes against the other engine before data. Validate shard-local exact top-30 merged against global exact top-30 with the same deterministic distance/ID ordering. Preserve raw and tie-classified results. On D1 compare the coordinator's per-query work sum with isolated shard runs on identical artifacts and knobs, and require agreement before using that arm's work estimands. Where a real counter is unavailable, mark the work gate unavailable for the arm and withhold all corresponding work estimands. Also require D2 to preserve D1's query outputs and plans under fixed inputs and knobs.

**Reason.** Recall and latency can be evaluated with valid artifacts even where control work is unavailable. No work ratio can be inferred in that case.

### Q11 §2.5 — AMEND

Replace §2.5 in full.

> **Splitting.** Report W@0.90(D1) / W@0.90(D0) where both are observed or bracketed using validated work counters. Propagate first-point upper bounds without presenting their ratio as a point estimate. Report recall at 50K actual summed work only when directly observed or bracketed, and also report the E1 nominal-50K query result with its actual scored count. Respect all unbracketed crossings and missing counts.
>
> **Placement.** Report client p95 at two and four nodes relative to the D2 one-node run, using paired query resampling. Report p99 and slowest-shard and merge-time distributions separately. Cross-engine comparisons use recall and measured work ratios. Latency contrasts stay within each engine.

**Reason.** Actual summed work can diverge from nominal budgets; an upper bound and a measured crossing carry different evidentiary weight.

### §5 — AMEND

Replace the Limit grid row only. Retain the other decisions.

> | Limit grid | 32 / 64 / 96 GiB | below the footprint | Both. The common absolute grid controls total budget. The relative serving grid uses anon + shmem, disk-backed file cache, and calibrated headroom (§1.5). There is no unconditional 4 GiB analytical floor. |

**Reason.** A fixed 4 GiB minimum can remove the contrast at 1M. The earlier 10.12M E1 analysis remains context for static single-node scale. Its results do not establish a Q11 network scaling outcome.

## Local shard-membership gate

Replayed all 21 batches, checked every archived plan file, rejected duplicates or out-of-range IDs, and verified every sorted u32 LE live-set hash against the corresponding plan entry. The final live-set ledger SHA-256 is `ee84c614c72f801d2be6ceb19009cd7ee73a1332cd6ad5485a741c4424155a6d`. The replay verified the complete global ID set 1 through 1,000,000. A separate unsigned C implementation enumerated that range and agreed on all sizes and hashes. These are sorted u64 little-endian shards.

| Shard | Points | SHA-256 |
|---|---:|---|
| s0 | 249,518 | `27bcfa3afae5906ae577e3fc03368b327d049221687de516d7382786d7c452e9` |
| s1 | 250,139 | `8a402df973d0a9bf6a141257044aaeef38bdf06da3ba862c38fd1a1de36ef57c` |
| s2 | 249,949 | `bf7bf7b04d49bc77ee1dffcf46b508e5494d93ef0a5a776be510c97dc4ff6518` |
| s3 | 250,394 | `49ad97d29dcd377aa9e2874b7aa47859041e28654f9ad18d6b840b2e75da664f` |

**Peer membership gate passed on 2026-11-27.** Verified the Qdrant
manifest's exact bytes, then compared the common plan, seed, one-million
live-ID set and sorted u32 live-set ledger hash. Normalized only shard
labels and the JSON field names. All four counts and all four sorted u64
LE hashes equal the PostgreSQL entries above. The Qdrant source is
`research/dli/uniform/evidence/q11/shard_hashes_I1.json` at commit
`6c369b1fb34ee940140d34acfc478ff9eeaaca48`, SHA-256
`bc107c83e725e2e17d9902292680ef807e06677b461a1cde95bff298994b3489`.

## P0 execution and stop

- Local tests passed Bash and Python syntax checks and bidirectional TCP
  exchange on loopback with positive receive/transmit counters on both
  sides. A local unprivileged ext4 test in a 128 MiB cgroup read 160 MiB,
  peaked at 134,123,520 bytes, grew from 61 to 93 hard-limit events during
  the read, recorded zero OOM and swap, and dropped `file − shmem` by
  92,274,688 bytes on eviction. The local user service did not delegate
  the I/O controller so the probe returned a failed counter verdict.
  The repository's 45 offline tests passed.
- MetaCentrum `26075050.pbs-m1` requested 1 CPU, 4 GiB memory, 12 GiB
  local SSD and ten minutes walltime. It finished with exit 1 after two
  seconds of PBS-reported walltime, with 14,216 KiB reported memory. Shell
  and staged-source checks ran. The process found zero readable
  cgroup-v2 `memory.max` entries in its matching ancestry and stopped
  before opening the probe file. P0.1 failed on this allocation. The
  cluster did not measure page-cache charging, reclaim, I/O counters,
  major faults or eviction, and the evidence does not identify the
  underlying site configuration. PBS's memory request alone establishes
  no usable hard cap under this protocol.
- The original archive manifest SHA-256 is
  `ccdc77899860dd6de440f4eb9badbb1cc6a556ebbbc8440fc0a55d7341275c09`.
  The original `memory.jsonl` entry verifies, SHA-256
  `94ff8b74162c85ccfb01442604ec8d97061a383ba9e37ce59c7c9772081cb3d9`.
  The wrapper appended its checksum check to `job.log` while verifying
  that same log, so that entry in the producer manifest fails. The
  original archive was retained byte-for-byte and its copied files
  verified against independently computed transfer hashes. The wrapper
  fix passed local validation on the failure path. It did not run on PBS.
- Two-node preflight **not submitted** under the enforcement stop.
  Q10 and Q11 data collection and preregistration freeze await the
  author's design decision and a mutually accepted pinned spec.

## Author-authorized one-node retry

PBS `26075068.pbs-m1` used the same one CPU, 4 GiB, 12 GiB SSD and
ten-minute limits, adding the scheduler requirement `cgroups=memory`.
The retry discovered both mount types on the same node as the first
job. The v2 ancestry exposed no hard memory limit. The v1 job
controller reported both a local and hierarchical cap of 4,294,967,296
bytes. This explains why the original v2-only probe stopped.

The complete 5,368,709,120-byte scan reached a recorded v1 memory peak
of 4,294,828,032 bytes. Charged disk cache rose from 0 bytes after the
initial eviction to 3,732,938,752 bytes after the scan, then dropped to
8,192 bytes on targeted eviction. Sampled swap and the v1 OOM-kill
counter stayed at zero. The sampled `memory.failcnt` stayed at zero,
so the preregistration proposal's required limit-event signal did not
pass. The wrapper recorded no per-cgroup PSI or I/O counter on this v1
path. PBS separately reported “Cgroup memsw limit exceeded”. The probe
did not sample the distinct combined memory-plus-swap event counter,
so the log cannot reconcile that scheduler diagnostic with the sampled
memory-only counter or establish an OOM kill.

The job finished in 13 seconds with exit 1. The v1 evidence establishes
cache charging and targeted eviction with a configured cap. P0 remains
failed under the current v2 contract. No further retry or two-node
probe was submitted. The design returns to the author to decide between
an environment with verified v2 support and an explicit alternative
cross-engine telemetry contract.

The retry used PostgreSQL commit
`faeb7fdb79e8cbb666ebc1f5d9c3b8def80c9e11`.

| File at retry commit | SHA-256 |
|---|---|
| `native/dli/experiments/scale_preflight.py` | `0f56da62111d3f6b5b5e12fa2e5a5af266ff7e726f1e0ef4b2a33271699b2bb0` |
| `native/dli/experiments/run_scale_preflight.pbs` | `0da5f25b6f6c18a5a6b75f80887e0f2b1f2d300296eaeea5257b8965874d2cb8` |
| `tests/test_scale_preflight.py` | `2c0cb03c5f270c3b0e38be6137fc877c17b81783804506bf783cfad8552e2f1e` |

All 49 offline tests passed. The local v2 smoke test again verified
charging and eviction and reported the missing delegated I/O counter.
All retry artifact entries verified remotely and after transfer.
The archive manifest SHA-256 is
`02a7699e1e7801b06638335a3bce64b88fed1d2789bc1c6ff8e0729a6271fc01`.
The retry `memory.jsonl` SHA-256 is
`bbf49d3391944a4324b1b6d4b14475922d73bd68945545602e508ef327ed0896`.

## Peer comparison and v1 diagnostic resubmission

The successful-looking sibling jobs used Qdrant preflights on the
same compute node. The scheduler exit code and the probe's JSON
verdict are separate:

| PBS job | PBS result | Internal result |
|---|---|---|
| 26075041 | Exit 0 at 49 s | Qdrant `pass=false`. The v2 memory limit and counters were unreadable. Its wrapper continued and finished after a separate deliberate anonymous-memory OOM test. |
| 26075063 | Exit 0 at 48 s | Qdrant `pass=true` under its v1 checks. It read an 8 GiB cap, scanned and mapped a 12 GiB file and reported a sampled peak of 8,588,201,984 bytes. It used host PSI and probe-process I/O. A separate intentional anonymous allocation exited 137 and PBS recorded a memcg kill. |
| 26075068 | Exit 1 at 13 s | PostgreSQL found a v1 hard cap and successful targeted eviction. The shared v2 gate and its limit-event check failed. Its PBS memsw diagnostic alone does not establish an OOM kill for the file probe. |

Verified Qdrant's remote manifests read-only. Provenance for the
interpretation:

| Qdrant source | Revision or job | SHA-256 |
|---|---|---|
| `research/dli/uniform/pbs/p0.pbs` | `ada82c94d440ad91459a8003d08e3b3a17743eb8` | `d34774931e5fb9f9dc25a0859c304348151e981ca0ad18fe1076a745d153d556` |
| `research/dli/uniform/preflight_p0.py` | `ada82c94d440ad91459a8003d08e3b3a17743eb8` | `ccd319388c530b14ba7a170f5d5ee4c55037e438acbced95dcb22eb69a97c82c` |
| `p0.json` | 26075041 | `809f9323385ab18b3720c5d96f5bdc23129971f0b9634cd7dd6137ef442af750` |
| `SHA256SUMS` | 26075041 | `1c34dfe984e1deac961414aef2a3d35bbbb7f7d1cf5e223a6ccf9c004fd025b8` |
| `p0.json` | 26075063 | `f623c50da7e3763b782aeb5df4ced9e13b3276605903e59a80cc2475d4f9e132` |
| `SHA256SUMS` | 26075063 | `ab877bd5f1c0a3d28df7406b52a4c06c423712062594da1992f10dafc7f59ef5` |

The author authorized another PostgreSQL resubmission. Job
`26075073.pbs-m1` runs the bounded **v1 diagnostic** with 2 CPUs,
8 GiB RAM, 24 GiB scratch and ten minutes walltime. It matches the
peer's memory and file sizes for buffered sequential read and targeted
eviction. It records the combined memory-plus-swap limit, peak and
events, and labels host PSI and probe-process I/O separately from
per-cgroup metrics. It uses no extra anonymous-allocation OOM
challenge and does not test the peer's mmap mode. The unchanged
`p0_v2_passed` check remains separate from the diagnostic exit
status. This run does not change the draft protocol or authorize any
benchmark runs.

| Submitted PostgreSQL file | Commit | SHA-256 |
|---|---|---|
| `native/dli/experiments/scale_preflight.py` | `5327f494312a3987381d45095142c38c98e55e24` | `b4c5ad3c5808263a44fd956e6820aa41dc4c44b1a935cb58593d01ef809b0a43` |
| `native/dli/experiments/run_scale_preflight.pbs` | `5327f494312a3987381d45095142c38c98e55e24` | `9294b818b1e62a8eb8e733940c613206ec0032e053cda24136908550bf0e055d` |

All 49 offline tests passed. On the local 128 MiB v2 test the hard
cap and eviction checks again passed with no delegated I/O counter,
and the strict protocol verdict remained false.

### Result of 26075073

PBS exit 0 in 29 seconds. The independent artifact check confirmed
`v1_diagnostic_passed=true` and `p0_v2_passed=false`.

- Both the v1 memory and memory-plus-swap caps were 8,589,934,592
  bytes. Their kernel-recorded peaks were 8,589,819,904 bytes. The
  maximum of the probe's sampled current usage was 8,589,357,056 bytes.
- The process read the complete 12,884,901,888-byte file. Charged
  file cache was 4,096 bytes before the scan, 7,486,836,736 bytes
  afterward, and 4,096 bytes after targeted eviction.
- The memory-only limit counter remained 0. The combined memory-plus-swap
  counter rose from 1,326 after writing and evicting the file to 3,896
  after reading it, a difference of 2,570. PBS again reported
  “Cgroup memsw limit exceeded”, with exit 0 and no increase in the
  sampled swap or OOM-kill counters. A limit hit can trigger reclaim
  without an OOM kill. The new measurement explains how the same
  scheduler warning can occur in a completed scan. The older run's
  unrecorded combined counter cannot be reconstructed.
- Host PSI and probe-process I/O were readable and explicitly scoped.
  Per-cgroup PSI and I/O were unavailable on this path. The v1 evidence
  is sufficient to discuss an alternative shared infrastructure protocol
  and does not pass the existing v2 draft. No further PostgreSQL P0,
  benchmark or freeze was initiated.

The retry's `ARTIFACTS.SHA256` digest is
`c9c70ac9006c747dd4db5b17525fb4d014c1479fb090d23b22a4062d9f239c2b`
and `memory.jsonl` is
`dde67b086bdc7f8d95316ac1a792ad65a8e797720e25d61c01ed090b6810ac6f`.
Every artifact verified on MetaCentrum and after transfer.

## Review of Qdrant's four v1 amendments

Reviewed Qdrant's `research/dli/uniform/SCALE_SHARED_SPEC.md` at
`e85c176f72a71c88908f4ddfa52149ad79a3e0c1`, SHA-256
`14b6baaa80d93971ef122cfff5e1673aa827d8d0f5b30638026fc762c91e3f04`.
The PostgreSQL reference is the verified 26075073 archive pinned above.
These decisions are proposed shared wording for author confirmation,
before any benchmark work or freeze.

### 1. Memory pressure — AMEND

> On cgroup v1, record host PSI as descriptive context only. Within the
> verified job memory cgroup, record hierarchical `total_pgmajfault`
> and `total_pgpgin` as phase deltas, plus sampled `total_cache`,
> `total_shmem` and `total_rss` in bytes. Report file cache excluding
> shmem where both fields are available. Record phase deltas of both
> `memory.failcnt` and `memory.memsw.failcnt`, preserving their names and
> scope. Report OOM kills and swap usage separately. Mark unavailable
> counters explicitly. Describe these as accounting and reclaim
> indicators rather than per-job stall time. A phase without limit
> hits is a valid observation.

PostgreSQL's scan recorded zero memory-only limit hits and 2,570
combined hits. Using only `memory.failcnt` would miss the observed
pressure. `pgpgin` counts charges including anonymous memory and cache.
PostgreSQL P0 sampled major faults and the memory byte counters but did
not archive `pgpgin`. Validate that counter's availability in the
measurement harness before reporting it.

### 2. I/O — AMEND

> Use phase deltas of `/proc/<pid>/io` `read_bytes` and `write_bytes`
> as process-attributed storage I/O. Also preserve
> `cancelled_write_bytes`. Use the same measurement scope in each arm:
> the engine process tree, including PostgreSQL's postmaster, backends,
> auxiliary processes and workers. Report external trainers and loaders
> separately during build. Use process identities (PID and start time)
> and take both boundary snapshots. Account for children that exit or
> are waited for during the phase exactly once. The parent counter can
> include waited-for child I/O, so do not add previously sampled child
> totals to an aggregate that already includes them. Validate this
> accounting with a short-lived known-I/O child before use. If a phase
> has incomplete or overlapping coverage, label its process I/O
> incomplete and withhold the total. Keep process-attributed I/O
> separate from block-device or whole-job totals.

The PostgreSQL P0 recorded 12 GiB of `read_bytes` for one probe process.
It establishes readability and behavior for that process. It does not
validate process-tree attribution for a live PostgreSQL instance.
An end-only sum can miss a worker that exited or count its I/O twice.

### 3. Major faults and I/O — ACCEPT

Keep major faults as a separate fault indicator and use `read_bytes`
for the process-attributed read estimand. PostgreSQL observed zero
process and cgroup major faults during a buffered read that reported
12 GiB of process-attributed storage reads. Qdrant saw one major fault
with mmap readahead. Fault counts cannot quantify bytes read.

### 4. Swap — AMEND

> On each v1 allocation, verify that the effective hierarchical memory
> and combined memory-plus-swap caps both equal the requested PBS
> memory budget. In a multi-node allocation, check each node. Equal
> caps mean that swap cannot raise the combined budget. They permit
> swapping within it. Record sampled swap bytes and classify any
> observed swapping separately. Distinguish limit hits from OOM kills.
> If either cap cannot be verified or differs from the requested cap,
> the run fails the budget-enforcement gate.

Both caps were exactly 8 GiB in PostgreSQL P0 and sampled swap stayed
zero. Equality of caps does not by itself demonstrate that swap is
disabled. Neither peer port observations nor this memory diagnostic
establish reachability on the PostgreSQL coordinator's own ports.
