# Constant-R DLI-best pilot stopped at the exhaustive work gate

**PBS job 26074468 exited 1 after 14:53 on tyra20.** Its archived
run reached batch 11 in the E1 control. The treatment did not start.
The exception is an application gate failure, with no scheduler
timeout, memory kill or PostgreSQL crash in the archived evidence.
PBS reported 36,252,592 KiB against 96 GiB requested. Keep the
Constant-R DLI-best pilot on hold under the standing stop rule.

## What the archive establishes

- Batches 0–10 completed. Their heap live counts and non-tombstoned
  posting counts were 100,000. At batch 11 the plan and heap ledger
  still had 100,000 live IDs, SHA-256
  1367d806f197e81a97d719576cca87602488dcfc55861a66f1fca8c805e33118.
- The batch-11 census recorded an empty buffer and one learned
  level, level 2. It had 145,000 physical slots and 100,130
  non-tombstoned postings, a difference of 130 from the heap ledger.
- At query 0, budget 320K, the named temporal index scanned all
  145,000 slots and recorded 100,130 scores. The returned ordered
  top 30 matched the exact SQL and source gold. Exact SQL used
  Seq Scan → Sort → Limit. Its rank-30/31 scores were
  0.41255321680132917 and 0.41291932202246573, with no boundary tie.
- The next budget, 2M, used the archived temporal_idx plan with
  Index Scan → Incremental Sort → Limit. The pilot requires 30 valid
  results and exactly as many scores as heap-live IDs at the full
  budget. The runner raised before persisting that query's output.
  The 320K measurement and census demonstrate the work-count
  disagreement. The exact 2M trace and returned count are unavailable.

## Interpretation and disposition

The native trace increments its count when scoring index postings
before executor heap visibility. A non-tombstoned posting and a live
heap row are different units. The archive does not contain a posting
TID identity audit for the 130 excess entries. It cannot distinguish
MVCC-retained entries, duplicate reachable references, or a defect in
posting deletion. The captured top 30 and non-tied boundary show no
wrong answer for the preceding query. They do not clear the frozen
full-search gate or establish that the mismatch is harmless.

Preserve the frozen gate and the failed archives. The evidence does
not authorize an infrastructure retry. The separate R3 Constant-R
runner uses the same strict equality for its exhaustive work check.
That run stays held until the shared accounting issue is understood.
The other DLI-best and previously released or independently authorized
workloads retain their own acceptance gates.

## Provenance

- Pilot source f363072d276de4c35b0196c3b1c633b27b3241a2, release
  vector.so SHA-256 942be0a8b9466b334d2291baf2aaa3656b4fd8d3b607d658298eb7fe850f3400.
- Windows Research-Results/2026-11-27-pg-dli-best/26074468.pbs-m1.metacentrum.cz
  contains the failed replay, plan, stage identity, job log and PBS status.
- The remote and Windows artifact manifests match and all listed files
  verified. ARTIFACTS.SHA256 digest
  0f509d32ba864e0f839a7739ca75dc7a8b7803495af8798cb1f5bc832963acf3.

## Author-authorized repeat

The author authorized a direct repeat on 27 November. PBS accepted
job 26074838 into q_1d with a fresh immutable copy of the original
deployment, stage-pg-best-const-retry.b6BLo5AB. The workload,
binary, exhaustive-work gate and resource request are identical.
The original failure remains part of the experimental record.

### Repeat outcome and batch correction

Job **26074838** exited 1 at **00:36:07**. E1 completed all 21
snapshots. The last progress line reports the last fully completed
snapshot, DLI-best batch 3. Its ledger contains all 576 scoring rows.
The failing snapshot was **DLI-best batch 4**, validation query 0.
The runner recorded only the 17 non-audit budgets for that query
and stopped before appending the 2M result.

The heap ledger contains exactly 100,000 IDs. Two threshold rebuild
publications are recorded for batch 4. After those publications the
buffer was empty and both learned levels had zero tombstoned slots
according to their census. Level 1 counted 10,335 live slots and
level 2 counted 89,800, for **100,135** non-tombstoned postings. At
320K the scan scored all 100,135 and returned the exact ordered
top 30 against both stored-halfvec and raw-source gold, with no
boundary tie. The 2M plan was captured but the
scored count and IDs for that invocation were not persisted. A
non-tombstoned slot count above the heap-live count survived the
treatment's rebuild path. Whether the extra slots represent
duplicate references, visibility, or deletion accounting requires a
posting-TID reconciliation. The failed gate remains in force.

The remote and copied repeat manifest verified, SHA-256
`b8db07c929b57ec50fe06fba43c48b5a9e8fd749a729dd7817f9b4848b8b3182`.

The [controlled TID audit and post-fix run](DLI_BEST_CONSTANT_R_TID_AUDIT.md)
reproduce the same count under heap cleanup-lock contention and retain
the original failed records.
