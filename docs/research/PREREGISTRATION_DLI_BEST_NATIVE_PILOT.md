# Native PostgreSQL DLI-best validation pilot

27 November 2026. Pre-data protocol. Cluster submission requires the
local rehearsal and immutable published release, and waits behind the
approved maintenance, trigger and descriptive R3 slot order. This is a
validation-only engineering and comparability pilot. It will not read
test-panel results or declare final benchmark superiority.

## Inputs and arms

Use the archived Qdrant Phase 3 1M plans on the canonical SISAP23 Float16
corpus, seed 20261121, 20 Shift and 21 uniform snapshots. Regenerate the
complete plan using the pinned planner script, query bytes and numerical
runtime. Compare file hashes, input metadata and exact live sets to the
archives before replay. The same PostgreSQL job runs both arms on one
node. Each arm sees every scheduled insert and delete in plan order.

| Scenario | Validation panels | Qdrant DLI-best | Qdrant E1 |
|---|---|---|---|
| Insert-only | val, 32 | 25942585 | 25859945 |
| Constant-R | val, 32 | 25942586 | 25859940 |
| Shift | mq_val, ids_val, ood_val, 32 each | 25942587 | 25859944 |

The control is native temporal E1 with the geometric rule, router reuse,
ordinary PostgreSQL index-cleanup VACUUM for deletes, and mdn_code. The
treatment adds threshold rebuild (>20% physically tombstoned slots),
ρ = 0.25 consolidation, and proportional allocation. Retain routine
PostgreSQL VACUUM in both arms. After it finishes on a delete batch, run
threshold rebuild until no learned component qualifies in the treatment.
Use independent equivalent tables. The prior validation pilot supplied
Qdrant's diagnostic ratios, while the two PostgreSQL arms are newly paired
under the same stored halfvec semantics.

## Grid, endpoints and admission

Use 1, 2, 3.5, 5, 7, 10, 14, 20, 28, 40, 50, 56, 80, 113, 160, 226, 320K,
and 2M for the separate exhaustive audit. Report achieved mean R@30 at
50K and the first work crossing of mean R@30 = 0.90 within measured
non-audit points. Report above-first-point and unattained conditions.
Compare the summed matched work of treatment and control over jointly
attaining snapshots, separately for each workload and panel. Report
the number attaining and one-sided attainment counts. Use paired draws
within each batch (10,000, seed 20261121) for descriptive 95% intervals
and count draws without shared attainment. Compare to Qdrant's 0.614–0.909
validation-panel range and state that its original full-search gate failed
in two workloads. Keep the 1.05 point-ratio stop.

1. Require exact plan hashes, distinctive workload labels, all evaluation
   rows and independent live-ID ledgers. Verify named DLI scans and forced
   sequential gold. Reject duplicate and non-live IDs.
2. Require native proportional and independent offline proportional
   to purchase identical whole buckets and score the same number of vectors
   on every row. Use held snapshots and the separate physical posting
   census to verify live counters and scored points. Report any ordering
   difference against separately retained exact IDs and rank-30 ties.
3. At 2M require the instrumented scan to score every live vector and mean
   R@30 ≥0.995 per batch and panel, both raw and exact-boundary-tie-excluded.
   Ground truth uses the exact PostgreSQL halfvec cosine scorer over the
   live heap and ID order as the deterministic tie break. Also report
   recall against archived raw-source Float64 gold as sensitivity.
4. Require ≥1 threshold publication and no learned component above 20%
   tombstoned slots after settling on Constant-R. For Insert-only and
   Shift require a larger final deepest level than E1 and aggregate
   shallower population ≤ ρ times that deepest population.

Use 8 AMD CPUs, 96 GiB RAM, 100 GiB node-local SSD and at most 24 h per
workload. This is a bounded allocation, with same-node evidence and
author resource stop rules. The archive must contain immutable stage
identity, release SHA-256, original plan and independent validation plus
raw curves, exact reference IDs, work and input traces. Check manifests
on MetaCentrum and after copying to the Windows research archive.

See [native design and binary](DLI_BEST_NATIVE_SPEC.md) for the pinned
source, recovery and binary gates. Preserve every failure and apply
the standing stop rules.
