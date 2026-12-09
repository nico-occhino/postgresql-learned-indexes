# Post-freeze merge preparation — 9 December 2026

**Status: prepared and tested locally; not merged into the research branch.** Author's policy (9 December): no rebase
ever; no merge into the research branch or `master` and no upstream update before the results freeze (about 10
January); stay on PostgreSQL 18.6 and pgvector 0.8.7 (`f37c13f`). The Task 4.3 runtime, stages and jobs
are unchanged. The merge into `research/cli-postgresql-20261128` happens after the Task 4.3 results freeze.

## What was merged (branch `engineering/merge-prep-20261209`, from research `43837e2`)
1. `engineering/page-leak-remeasure-20261208` (contains `engineering/dli-best-20261127`): DLI-best native support,
   drained-buffer, anchor and metadata reuse (the page-leak fix, PASS at 10M), the page-leak driver mode. Merge commit
   `396b433`, no textual conflict.
2. `engineering/dli-planner-20261124`: the temporal cost estimator and the in-server maintenance worker. Merge commit
   `e5a481d`, no textual conflict.
The merges bring ten engineering documents into flat `docs/research/` (to be filed into the folders at the real merge).

## Tests on the merged tree (local, PostgreSQL 18.6)
The pinned 18.6 Ubuntu packages left the archive on 9 December (`apt` now offers 18.7), so `run_wsl.sh` cannot
download them; a local, uncommitted variant used a copy of the sealed Task 4.3 PostgreSQL 18.6 runtime (`runtime.tar.gz`
of build 26336463, source build with server headers) instead, with the rest of the script unchanged.
- **Python unit tests:** 251 passed (13 skipped).
- **Native SQL suite** (`--learned`): exit 0, **41 PASS** (the research branch: 40).
- **Fault-injection build** (`DLI_RECLAIM_TEST_BUILD=1`): native suite exit 0, 41 PASS; then, on a Debian-layout view
  of that build:
  - `run_recycle.sh` — exit 0: flushed-WAL crashes at every injection point (append, reservation, page image and WAL,
    selector, retirement, vacuum), reader lock before reservation and overwrite, heap TID reuse after recycling,
    rollback of a partly consumed extent and retry, recovery;
  - `run_dli_best_consolidation.sh` — exit 0 (known answers, interrupted publication, retry, committed WAL recovery);
  - `run_dli_best_vacuum.sh` — exit 0 (20% threshold, MVCC-approved deletion, interrupted and committed rebuild);
  - `run_dli_best_cleanup.sh` — exit 0 (buffer-pin contention and the audited cleanup).
- **Not run locally:** `run_recycle_restore.sh` (needs a cleanly stopped 125K research-cluster copy) and
  `run_dli_best_allocation.sh` (needs a reference binary); both are run at the real merge.

## Before the real merge
- Pin a PostgreSQL 18.x package source again (or switch `run_wsl.sh` to the sealed runtime), so the native suite runs
  without the local variant.
- Run the two suites above, file the ten documents, and show the planner choosing the DLI index unforced.

**Update, 9 December 2026 (afternoon).** `native/lmi/tests/run_wsl.sh` on `engineering/merge-prep-20261209` (`9ddd7f3`)
now accepts `PG_RUNTIME=<unpacked sealed runtime of build 26336463>` instead of the pinned Ubuntu 18.6 packages, which
left the archive; it refuses any server that is not 18.6. The learned suite on the merged tree passes in this mode
(41 PASS, exit 0), so the merge preparation stays testable without a local variant script. Still no merge into the
research branch and no upstream update before the freeze.
