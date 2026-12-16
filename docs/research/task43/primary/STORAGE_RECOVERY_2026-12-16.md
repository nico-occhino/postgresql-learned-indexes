# Eight W3 windows lost to a storage access fault, 16 December 2026

Eight W3 S-LMI windows ended with exit 1 on 15 December, not at their time limit. Every error log ends in
`PermissionError: [Errno 13] Permission denied`, between 22:07 and 22:43 CET, on six elmu1 and eluo1 machines.
The refused files were on two separate storages: the sealed plans (budejovice1) and the job's own output folder (plzen1).
One log names the plan file `W3-20261201/batch_03/insert.u32`, unchanged since 28 November and readable again now.

| Job | Window | Machine | Last batch rebuilt |
|---|---|---|---:|
| 26539603 | ids 20261201, batch 18 | elmu1-10 | 2 |
| 26539606 | mq 20261201, batch 17 | elmu1-20 | 0 |
| 26539607 | mq 20261201, batch 18 | elmu1-13 | 0 |
| 26539617 | mq 20261205, batch 19 | eluo1-3 | 2 |
| 26539618 | ood 20261205, batch 16 | eluo1-3 | 0 |
| 26539619 | ood 20261205, batch 17 | eluo1-4 | 0 |
| 26539620 | ood 20261205, batch 18 | eluo1-3 | 0 |
| 26539621 | ood 20261205, batch 19 | eluo1-5 | 0 |

**Cause.** A temporary loss of access to network storage on these machines. What caused it on the cluster side is not known.
It is not a fault of the index, the runner or the data: other jobs of the same arm kept running on the same machines and
were writing normally at 03:07 CET on 16 December.

**No measurement existed.** All eight were still rebuilding the index. Their `rows.jsonl`, `oracle.jsonl` and `plans.jsonl`
are empty, so nothing was seen or discarded by rerunning.

**Two had no failure marker.** 26539606 and 26539607 could not write `FAILED.json` either. The dispatcher still recorded
them as failed from their exit status.

**Action.** The author authorized fixing and resubmitting errors on 16 December. Each window is rerun once as attempt 2,
unchanged: same v5 plan (`a5633442…`), stage, runtime 26336463, batches, queries, grid, gates and 16 h request. The first
attempts stay as evidence. Machines are not excluded, because access has recovered on them.

## Three more windows damaged by the same fault, found 16 December, 11:57 CET

All eight attempt-2 windows above passed verification. Three windows that had seemed to survive the fault did not:

| Job | Window | Ended (CET) | Rebuild records lost |
|---|---|---|---|
| 26539602 | ids 20261201, batch 17 | 04:44 | two in `batches.jsonl`, two in `runtime.jsonl` |
| 26539612 | ids 20261205, batch 19 | 05:42 | one in each |
| 26539616 | mq 20261205, batch 18 | 05:05 | one in each |

Writes made during the fault were lost, leaving zero bytes in the files. The system reported the error only when the
files were closed, after the evaluated batch had finished. This corrects the statement above that other jobs were
writing normally: that was judged from file times, not contents.

**Measurements exist this time.** `rows.jsonl` (15,000 lines), `oracle.jsonl` (1,000) and `plans.jsonl` (15) parse in full.
Only file structure and line counts were checked. No recall, work or latency value was summarised. The archives have no
`gates.json` or `driver_complete.json`, so the windows stay failed and their rows are not used.

**Other windows.** All 69 verified windows whose rows were last written after 21:00 CET on 15 December were scanned. Every
line parses, every row, oracle and batch count is as planned, and no file contains a zero byte.

**Decision, 16 December.** These windows already held measurements, so they were not rerun until the author decided. The
author chose to rerun all three once, as attempt 2, with the same plan, stage, runtime, grid, gates and 16 h request. The
first attempts stay as evidence. Their measurements are not used, whatever the reruns show. No value had been examined.
