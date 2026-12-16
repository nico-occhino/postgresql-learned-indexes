# Native DLI-best implementation specification

27 November 2026. Implementation on engineering/dli-best-20261127 from
engineering commit 6fa07d2. Frozen R3 release, jobs and staging are separate.
The control is E1, using the existing router-reuse and geometric compaction
rules. DLI-best adds independent threshold rebuild, consolidation and
population-proportional allocation. Do not admit a pilot until each
mechanism is independently verified.

## Pinned Qdrant provenance

Paths are relative to research/dli in nico-occhino/qdrant. Each digest is of
the exact Git blob's bytes. The final benchmark rule explicitly picks
population-proportional allocation. The earlier text about calibrated
allocation precedes the frozen tie-break.

| Source | Commit | SHA-256 |
|---|---|---|
| final_benchmark/PREREGISTRATION.md, treatment line 109 | 34dbeffd7517c829f305c7887859a9544de7c867 | f55bf2117aa19538be046748ba5c8b485871b775228db153fa4bddce5350f1c6 |
| emma_path/DLI_BEST_RULE.md | 066f19c20463ce75cc6e90f17a26a2951fcedfc0 | 3ce5d32ae06d92d03cc4a8e0bb386d9d89684dfcda9aa7243239616f5fa722d4 |
| emma_path/RESULTS_PHASE3_PARTB.md | 066f19c20463ce75cc6e90f17a26a2951fcedfc0 | e444991e6b5cf481c383cfe23f5e4109b9288e5d1797cfe0265baa84b0a242b1 |
| emma_path/RESULTS_PHASE3_DELETES.md | 066f19c20463ce75cc6e90f17a26a2951fcedfc0 | fead842988335f5c4404955313bbfdd2022479db6f189fb2e1a1d161f7b6294b |
| policy_replay/RESULTS_POLICY_REPLAY.md | 34dbeffd7517c829f305c7887859a9544de7c867 | a07677cf261be4f571bab086b9dc46d56eda00a5f4d1654e55c328e2cdfaf336 |
| dli_best/RESULTS_INTEGRATION_PILOT.md | 34dbeffd7517c829f305c7887859a9544de7c867 | e956d72fbcb8f7347514abbd0f33bdf71ed1be1a852857c5c195812d7df9899d |

The allocation and scheduling contracts are the functions select_proportional,
consolidation and plan_vacuum in dli_bucket_plan.rs and dli_schedule.rs at
34dbeffd7517c829f305c7887859a9544de7c867 under
lib/collection/src/collection_manager.

## PostgreSQL contracts and independent switches

1. **Threshold rebuild, off by default.** Standard PostgreSQL VACUUM remains
   responsible for deciding that an index TID is removable under MVCC.
   Tombstoned posting slots consume the physical budget until rewritten.
   An owner-only maintenance statement, after ordinary index-cleanup VACUUM,
   measures a stable hierarchy under the existing heap and index lock order.
   It picks the deepest learned level with positive live population and
   strictly more than one fifth dead slots, keeps that level's router and
   bucket assignments, copies only surviving postings, and publishes a new
   generation while retaining the active buffer and all other levels. Repeat
   until no eligible level remains. An uncommitted delete or a tuple pinned
   by an old visibility horizon does not count as dead. The safety signal
   is the AM's VACUUM-approved tombstone and can lag the engine's current
   live-row count. Report both notions when comparing to Qdrant soft deletes.
2. **Consolidation, off by default.** First compute the ordinary geometric
   target. If a deeper occupied level D exists, jump to it only when the
   ordinary target output is strictly greater than D's live population / 4
   and the buffer plus every level through D fits D's capacity. Exact
   boundary equality keeps the default target. Reuse the destination model
   and retained bucket assignments. Reuse the existing owner check, lock
   order, generation selector, page ownership and retirement protocol.
   Export and publication must derive the same target under the same locks.
3. **Allocation GUC, mdn_code by default.** Always buy the full mutable
   buffer in proportional mode. Allocate each learned level
   max(1, floor(budget × vacuum-live population / total learned vacuum-live
   population)), with minimum one if the total is zero. Use checked wide
   arithmetic. Buy entire nonempty posting lists in that level's baseline
   score order, using physical slot counts for quota depletion. Preserve
   tie order by ordinal and exhausted search. The independent control
   computes the same selection with Python integers, separate from the
   native helper. For an efficient serving path the live populations must
   come from WAL-consistent index metadata, with mutation and crash ordering
   covered explicitly. An unreported exhaustive posting walk before each
   query would invalidate the measured work interpretation.

The generation selector is the publication commit point. A new generation
references only fully WAL-logged model bytes, directory, postings and buffer.
A rebuild retains its original active buffer anchor. Retire only replaced
posting and metadata components and keep any shared model alive. Keep the
fallback invariant and existing same-transaction reuse restrictions. Off
switches preserve E1's on-disk format, order, routing work and SQL results.
No native allocation or maintenance variant may silently fall back to heap
search. A new exact control uses a separate forced sequential SQL plan.

## Verification and pilot admission

Require the native, corruption, recycle and restart/restore gates, committed
and interrupted WAL recovery for consolidation and threshold rebuild, and
an all-off E1 known answer covering topology, selected bucket work and IDs.
Verify proportional work versus the offline control at every query, budget,
panel and batch. Record any rank-30 score ties separately. Bind a release
binary with no debug hooks to a fresh SHA-256 and immutable stage only after
those gates and a local pilot rehearsal pass.

The subsequent preregistration will mirror the Qdrant integration pilot's
Phase 3 plans and validation cohorts, using seed 20261121. PostgreSQL must
compute gold from its own stored halfvec representation with the exact SQL
scorer and audit native exhaustive results against it. The Qdrant pilot
passed workload and native/offline work checks but failed its original
0.995 full-search gate for Insert-only and Shift. Most misses came from
comparing raw Float16 source gold with cosine-normalized Float16 storage.
Report the PostgreSQL raw, boundary-tie-excluded and raw-source sensitivity
independently. Do not relax the gate or assume the PostgreSQL representation
avoids the issue before seeing evidence.

## Implemented interface and evidence

- `SET dli.temporal_consolidate=on` selects the strict 1/4 override.
- `SELECT dli_research.vacuum_temporal('temporal_idx')` is the opt-in
  threshold rewrite after normal index-cleanup VACUUM. The SQL extension
  migration adds this owner-checked maintenance entry point in version 0.12.
- Build the index with `track_live=true` and select
  `SET dli.temporal_allocation=proportional` for proportional scans.
  An existing untracked learned level is rejected by the proportional
  route. Rebuild to enable tracking for the whole hierarchy. An existing
  tracked root continues tracking through VACUUM even if the relation
  option is subsequently disabled, so its counter cannot silently stale.
- Tracked roots use a previously unused level-directory field for live+1.
  The same Generic WAL record updates a posting page and decrements its
  root's counter. Copy-on-publication initializes counters from the new
  sealed populations and keeps unchanged tracked roots attached. Queries
  read the counter during the existing directory scan. Independent
  census and routing evidence reconcile counters, bucket contents and
  actual work. A concurrent VACUUM can advance the serving view as a scan
  reads directory roots. PostgreSQL heap visibility decides result IDs.

Native consolidation and threshold rebuild passed focused before-selector
crash, retry, and committed restart checks. The allocation fixture compared
20 rows against the previous E1 release with all switches off, using
byte-identical JSON for bucket populations, scored work and returned IDs.
It also checked 20 proportional rows before VACUUM and 20 after interrupted
VACUUM recovery, then repeated VACUUM and reproduced the recovered evidence.
Native SQL/corruption suite emitted 31 PASS markers. Recycling passed in
legacy, drained-buffer, buffer-anchor and metadata modes (15/17/19/21
markers). The stopped 125K restore passed three further publications and
exact restart/recovery. These are controlled engineering gates.

The release build is derived from native milestone 9fc5b7d96d0542c4bee225a01099be489b0d90f5.
Release vector.so SHA-256:
942be0a8b9466b334d2291baf2aaa3656b4fd8d3b607d658298eb7fe850f3400.
Compile uses GCC -O2 -ffp-contract=off without DLI_RECLAIM_TEST_FAULTS.
The release does not contain the fault-injection GUC strings.

Additional reference blobs at Qdrant commit
34dbeffd7517c829f305c7887859a9544de7c867:

| Source | SHA-256 |
|---|---|
| dli_bucket_plan.rs | bdf7e87f53df15d9ec32301112cbb2de83df4ec63e2ff2b1387f446a8c1e9da5 |
| dli_schedule.rs | 4ca6235b7e0880368485cff1d81be89e90c412bccfa3ddbbb31ec5aa1efdff6a |
| research/dli/dli_best/INTEGRATION_PILOT.md | 497e240ec539d50de195b059b036da996fa8da27334892e287bbb5ff6f062e10 |
| research/dli/policy_replay/PREREGISTRATION.md | 8b244e8533ce44c0c94207ddda6c694b7190159ff71aad1b7608ee81c398500f |
