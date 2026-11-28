# DLI-best Constant-R post-fix amendment

28 November 2026. Author-authorized post-fix validation run. The
original pilot and its two failed archives remain part of the record.
This amendment applies only to the DLI-best pilot's isolated Constant-R
harness, on both E1 and DLI-best arms.

The fixture reproduces 100,135 scored postings for 100,000 heap-live
IDs when 27 heap pages are pinned across ordinary VACUUM. PostgreSQL
`VACUUM VERBOSE` reports 135 dead versions missed due to cleanup-lock
contention. The controlled TID audit identified every retained
posting and its level and publication. Heap visibility correctly
excluded each deleted ID. Rebuilding a component from its
non-tombstoned postings retains rows that ordinary VACUUM has not
certified removable. The controlled reproduction establishes a
failure mechanism. The original PBS archives do not have heap
pages or VACUUM diagnostics with which to identify the original
blockers or TIDs.

After the existing `VACUUM (INDEX_CLEANUP ON)`, count the physical
non-tombstoned postings in the current graph against the verified
heap-live ledger. If the count is high, execute one additional
`VACUUM (INDEX_CLEANUP ON, VERBOSE)`, record its report and recount.
Perform this check before threshold rebuild or evaluation. Stop on
an initial shortage or any unresolved disagreement. The validator
requires a complete cleanup ledger for delete batches, and the
post-publication exhaustive gate still requires full work, live
distinct results and exact recall against the same oracle. The
second pass uses PostgreSQL's ordinary MVCC rules. It never marks a
posting dead independently.

The post-fix run uses the same frozen input, oracle, policy switches,
budgets, resource limits and exactness gates. Report how often the
optional second cleanup executes and retain the extra work ledger.
The release retains the byte-identical fault-free native binary
`942be0a8b9466b334d2291baf2aaa3656b4fd8d3b607d658298eb7fe850f3400`
to isolate the harness change. A fresh rebuild from the same native
source produced SHA-256
`eccb88ae933b8b363cbeb98b0974919213ba722393af2670eafe40cfd7d8af5b`.
Both binaries lack the DLI fault-injection GUC. The fresh build has
a different binary digest and is not the one staged for comparison.

The access method and frozen R3 release `888adc8` were not edited.
A local E1 replay demonstrated that the same incomplete cleanup
condition can arise without DLI-best switches. There are no accepted
frozen R3 Constant-R windows. Keep all three held until the separate
frozen runner has an author-approved disposition. This result does
not retroactively change accepted runs that passed exhaustive checks.
