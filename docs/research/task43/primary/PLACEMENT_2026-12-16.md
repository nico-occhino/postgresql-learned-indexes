# A14.3 CLI S=4 queries 181–271: placement change, 16 December 2026

Written before the change. Job 26532212 is the second attempt of this window. The
[15 December recovery](RECOVERY_2026-12-15.md) tied it to adan40, adan43, adan46 and adan47 because the first attempt ran
on a suspected faulty machine, adan42. It has waited since 15 December, 11:52 CET, because those four are never free
together. At 14:11 CET on 16 December none of the four had room, while six other adan machines besides adan42 did.

The author approved withdrawing the job and resubmitting the same window on any four adan machines except adan42.

- The job has not started, so no output or measurement exists.
- Unchanged: batches, queries, grid, gates, stage, runtime 26336463, cluster, processor check, four distinct machines,
  18 h request.
- Changed: `vnode=^adan42` replaces the four named machines. The dispatcher accepts this only for a named replacement.
- The withdrawal is recorded as a failed attempt 2 in the ledger. The replacement is attempt 3.
