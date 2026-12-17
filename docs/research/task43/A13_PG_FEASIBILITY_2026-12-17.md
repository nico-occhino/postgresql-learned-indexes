# A13 at 100M in PostgreSQL: feasibility, 17 December 2026

**Status: investigation only.** No protocol is frozen and no job was submitted. The decision of 8 December stands until the author
changes it: PostgreSQL does not run A13.

**Finding.** E1, DLI-best and HNSW look feasible at 100M, in four windows of at most 20 h per arm. The code needs five changes first, and the
job needs a large machine: about 384 GB of memory and 800 GB of local disk. CLI and C-CLI do not fit. The estimates below come from the
10M run and local tests. Nothing has been run above 10.12M in PostgreSQL.

## What was checked

| Question | Evidence | Result |
|---|---|---|
| Ingestion time, E1 | Exact merge schedule with the unit costs of job 25840511's predecessor 25828450. The same model gives 3.4 h for that run, which took 2.8 h | **About 38 h** at 100M with buffer 10,000 |
| Same with buffer 5,000 | One publication needs 100,000 buckets: about 104 h in one step, and the code allows at most 32,768 buckets | Not possible. Use 10,000, as Qdrant's A13.11 |
| Longest single step | First merge into level 4, 11M rows | About 2.8 h, so 20 h windows work |
| Memory, E1 | A merge keeps every row of the target level in memory, at about 2 KB each. The 5.5M merge peaked at 13.4 GB | **About 210 GB** for the last merge of 99M rows |
| Code limits | Model 5.5 MB of 16 MB; 17.6M retired pages of 33.5M; block numbers and integer IDs | Fit |
| HNSW inserts | Local test on real vectors, 400K rows: 7.9 ms per row on one connection, 0.51 ms on 14 | Parallel inserts are essential: roughly 20–30 h for 90M rows if the cost per row grows 1.5–2.5 times |
| HNSW first build | 0.16 ms per row with 8 processes at 100K and 400K | Under an hour for 10M if it stays in memory |
| HNSW size | 2.0 KB per row | About 200 GB, which must fit in memory |
| Disk | Table about 164 GB. E1 index up to about 306 GB while a level is rewritten | About 500 GB plus WAL |

DLI-best is not modelled. At 1M (ArXiv W1) its maintenance took 15% longer than E1's. In Qdrant's 100M windows the two were close.

**Correction.** Earlier on 17 December the HNSW build at 100M was said to need a week or more. That assumed one connection.

## What must be built and tested first

1. **Buffer size 10,000.** It is a constant in the C code. The change needs a build and the crash suites.
2. **Save and resume.** Today every job replays the stream from the start. A window must save the stopped data directory and the trainer's
   position, and the next one must verify them.
3. **Exact answers computed beforehand.** Our driver scans the whole table for every query. One separate job computes them once from the
   stored vectors, and a few queries are checked by a full scan and a full index search.
4. **Membership checks without Python sets** of 100M IDs.
5. **Parallel HNSW inserts.** This differs from the one-connection inserts of the 1M studies and must be stated.

CLI and C-CLI export and compare all index members through JSON and Python at every batch. That does not scale, so they stay out. IVFFlat rebuilt every five
batches is possible but comes last.

## Schedule and risks

Per arm: about 38 h of ingestion, an estimated 10–15 h of evaluation at batches 0, 5, 10, 15 and 20, and the state copies. Windows of one arm run
one after the other, so at least three days per arm, with the arms in parallel. Queue time for large machines is extra and unknown.

| Risk | Effect |
|---|---|
| Large machines | Enough without `halmir`, `turin` or `zenon`: see below |
| State copies of about 500 GB | Unmeasured. Qdrant's copies took up to two hours each way |
| Costs above 10M are extrapolated | A 10M rehearsal measures them before any 100M job |
| Results freeze about 10 January, and a second analysis is needed | Stop rule: a window must end by 31 December, or the arm is reported as not completed |

## Proposed gates

1. Code, crash suites and a local resume test: a resumed run must equal an uninterrupted one in every row.
2. **10M rehearsal** on the cluster, one job per arm, validation queries only. It checks the time, memory and disk model.
3. Author freezes the protocol. Then 100M, or 10M if the rehearsal misses the limits.

A 10M result is useful either way: it can be reported as the PostgreSQL scale study if 100M stops.

## Machines, checked 17 December, 13:52 CET

AMD machines whose free resources fitted 16 CPUs, 384 GB and 800 GB of local SSD at that moment, outside the three excluded clusters:
`bee` 5 of 10, `galdor` 3 of 20, `adan` 2 of 48, `farin` 2 of 4, `elmu1` 1 of 25, `hildor` 1 of 18, `elbi1` 1 of 1 and `alfrid-smp`
1 of 1. Free resources do not guarantee a start. One cluster per arm set keeps the processor equal: `adan` (756 GB, EPYC 9554) and
`elmu1` (755 GB, EPYC 9474F) are the largest of these. Storage quota free: about 3.2 TB on brno2 and 3.2 TB on plzen1, against about 500 GB per saved state.
