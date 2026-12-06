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

The current pinned combined DLI-best overlay predates the native CLI AM and does not provide it. Registry/request support is not runtime admission. No native CLI/C-CLI memory/distributed result is claimed. Four arms across S=1/2/4 imply up to 12 main jobs before window splitting; every node requests 8 CPUs/96 GB and every window is <=24 h. Exact job lists and runtime projections await feasibility. The 20 December D-PG feasibility stop date and January results freeze remain unchanged.

## Verified at this checkpoint

19 focused offline tests passed: cgroup v1/v2 parsing and cap rejection, CLI work trace identity/rejection, two-shard CLI/C-CLI fan-out accounting, relation/selector ownership, existing memory rounding and process-I/O identity checks. No native or multi-node test ran for these additions. No memory B, F, cap, recall, latency or scale measurement is invented.

## Shared runtime stop

The separately authorised additional build 26333986 exited 2 after 25 seconds. Configuration passed and Bison generation now succeeds, but PostgreSQL's Perl generators cannot locate File::Compare and FindBin in the relocated toolchain. This is another toolchain data-path issue. The one-job author exception is exhausted; no further build is submitted. The failure and affected log are preserved. Reopening that build stage requires an author decision. Independent memory/distribution preparation proceeds as requested, but compute gates remain blocked on a verified runtime with the required AMs.

## Distributed scratch regression

The recent PBS jobs expose `job_<number>.pbs-m1` scratch directories, while the older node helper accepted only `job_<number>`. The helper now accepts exact numeric, short-server and full-server forms derived from the supplied PBS job ID, checks that the resolved directory remains within that node's user scratch root, and fails if multiple different directories match. It never uses another node's SCRATCHDIR or a prefix glob. The new regression exercises the observed short-server form and ambiguity rejection. Fifteen bootstrap/node/worker tests passed, including the existing bare-environment and log-freshness checks. Together with the 19 memory/accounting tests above, 34 focused tests passed across the two suites. No native multi-node run was performed.
