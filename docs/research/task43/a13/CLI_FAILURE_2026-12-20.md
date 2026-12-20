# A13-PG at 100M: CLI window a failed, cause and fix

20 December 2026. Written before any rerun. No search result of any arm was read for this note.

## What happened
Job 26633391 (CLI, window a, node adan42) loaded the first 10M rows, built the index and ended the evaluation at batch 0. About one minute into the
inserts of batch 1, all 16 writers stopped with `invalid CLI posting page at block 11259`. The job stopped with exit 1 and wrote `FAILED.json` and no
completion marker. Windows b, c and d (26633392-94) were removed by their dependency and never ran.

## Cause
A CLI bucket is a chain of pages. When its first page is full, or it has none, an insert adds a page at the end of the index. The PostgreSQL call used for
this leaves the relation extension lock to its caller. pgvector's own insert takes it; `CliAppendPosting` did not. Two writers that add a page at the same
moment for different buckets can then get the same page, and the second overwrites the first.

Every read of a chain checks owner, bucket, position and checksum, so the fault stops the run. It does not give a wrong answer silently.

## Why earlier tests did not show it
The resume test and the native tests insert with one writer. The 10M trial and check use 16 writers; the fault needs two page additions at
the same moment, and did not happen there. Their driver also compared the whole index with the table at every maintenance step.

## Other results
- **Earlier CLI and C-CLI studies:** one writer per server. Not affected.
- **E1 and DLI-best:** one writer in this study. Inserts of one index also share one lock, and maintenance locks the whole index. Not affected.
- **HNSW and IVF/5:** pgvector's own inserts, which take the lock. Not affected.

The other 16 windows continue unchanged with the build of `a656d86`.

## Fix
`cli_postings.c` takes the extension lock while it adds a page, as pgvector does. Page format, routing, training, maintenance and search do not change.

| Check, same test on both builds | Build `a656d86` | Fixed code |
|---|---|---|
| `native/cli/tests/parallel_insert.py`, 16 writers, about 4,000 added pages per round | stops in round 0, both tries, same error | 10 of 10 rounds, every row present once |
| The same with 32 writers and 256,000 rows per round | not run | 10 of 10 rounds |

On the fixed code these also pass: 266 unit tests (14 skipped), the full native and crash suite (41 PASS lines, exit 0), the resume test of CLI and C-CLI,
the model-cache and export test on real rows, and one driver run of six batches with 16 writers (250,000 synthetic rows).

The gate job now runs both forms of this test.

## Proposal, approved by the author on 20 December 2026 and submitted
1. A cluster build of the fixed commit, then the gate.
2. If both pass, the four CLI windows again from the start, under the same protocol, design, exact answers and limits. Nothing of job 26633391 is used.
3. The result page states that CLI ran on the fixed build and the other arms on `a656d86`.
