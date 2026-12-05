# PostgreSQL Task 4.3 job plan — 5 December 2026

**Plan only; no Task 4.3 job submitted.** This is the short resource envelope to review before any MetaCentrum submission. The scientific protocol remains `PREREGISTRATION_TASK43_DRAFT.md`, which is not frozen. The durations below are request ceilings, not runtime measurements. Every eventual window includes its prefix replay and must be split at batch boundaries if a conservative rehearsal projection exceeds 24 h. No test-panel primary starts before the author freezes the protocol and authorizes its exact job list.

| Stage and proposed job IDs | Jobs | Per-job request ceiling | Gate before next stage |
|---|---:|---|---|
| F-PG 100K rehearsal: `pg-f-filter-100k` | 1 | 8 CPUs, 96 GiB, 4 h | Verified shared A10 payload/gold hashes, named plans, scored-work accounting, exact filtered known answers, runtime projection |
| F-PG primary: `pg-f-{W1,W2}-{E1,DLI-best,HNSW,IVFFlat}` | 8 initial windows, more only if split | 8 CPUs, 96 GiB, ≤24 h | Every frozen batch and selectivity; 11 independent cells, correlated W1 descriptive; IVFFlat separate family; archive validation |
| M-PG base/enforcement: `pg-m-base-100k` | 1 | 8 CPUs, 96 GiB, 4 h | Measure B and F, prove cgroup and cache charging, freeze exact MiB caps; stop if unsafe |
| M-PG full builds: `pg-m-build-{E1,DLI-best,HNSW,IVFFlat}` | 4 | 8 CPUs, 96 GiB, ≤24 h | Same W1 snapshot, separate heap/index/fork sizes, admitted built snapshot |
| M-PG capped evaluations: `pg-m-eval-{E1,DLI-best,HNSW,IVFFlat}-{1,0.5,0.25}` | 12 | 8 CPUs, each cap ≤96 GiB, ≤24 h | Budget = ceil_MiB(B + fF), correct answers, cold/warm protocol, limit enforcement |
| D-PG 2-node feasibility: `pg-d-2n-100k` | 1 | 8 CPUs total (4/node), 96 GiB total (48/node), 4 h | Coordinator parity, four-shard ID partition and global top-30, per-request summed work, same CPU model |
| D-PG main: `pg-d-{DLI-best,HNSW}-S{1,2,4}` | 6 initial windows, more only if split | 8 CPUs and 96 GiB total, ≤24 h | Shared plans, exact merge gate, no missing shard, within-engine client latency |

Initial envelope: **33 PBS jobs** if no primary window needs splitting. At most 4 hours are requested for each of the three feasibility jobs; all other requests are at most 24 hours. This is an upper-bound request schedule, not an observed 33-job runtime or a promise that node placement is feasible. Memory evaluation caps may be below 96 GiB. Main distributed runs require same-model nodes and an allocation fitting the *total* per-job ceiling; if whole-node placement cannot meet it, return that resource decision to the author rather than change the protocol.

The immediate author decision is whether to authorize the three feasibility jobs when their scripts and input hashes are ready. Primary filtering, capped-memory and multi-node main jobs require separate explicit authorization after the rehearsals yield measured window projections. Qdrant's released filtering and memory documents are comparison context; PostgreSQL work and latency must use its own stored representation, actual SQL plans and observed counters. No cross-engine latency ratio is planned.
