---
name: database-lifecycle-review
description: Review a database index change for visibility, publication, recovery and concurrent-access defects.
---

Read the pinned commit, parent diff, actual call sites and tests independently.
Inspect extension SQL, AM callbacks, scan memory ownership, planner/executor contract, page pins, content and relation locks. Follow heap TIDs across old snapshots, VACUUM and reuse. Trace WAL ordering, abort/retry, recovery and generation visibility. Require SQL plans and result checks from a disposable cluster plus a deterministic interrupted-publication test where relevant.
Report each finding with severity, path and line, violated invariant, reproducible evidence and smallest suggested correction. Identify untested risks separately. Keep review read-only unless asked to implement a fix.
