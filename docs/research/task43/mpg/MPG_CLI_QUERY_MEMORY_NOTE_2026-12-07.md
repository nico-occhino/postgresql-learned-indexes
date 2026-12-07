# M-PG: CLI and C-CLI query-time memory against B — dated pre-data note, 7 December 2026

**Written before any M-PG capped evaluation; changes no budget.** Requested after Qdrant's A14.2, where the MLP-routed
CLI did not fit its budget B + F even at f = 1 (capped p50 424 ms against 37 ms uncapped, about 5,300 major faults per
query) while C-CLI fitted; Qdrant has not determined the cause (`RESULTS_A14_2_MEMORY_CLI.md` §3). Question: do this
repository's frozen B and F account for the PostgreSQL CLI's query-time memory at 1M? No job was run for this note.
**Every figure below that is not quoted from a record is arithmetic from the code and the recorded model shapes, not a
measurement.**

## Where the PostgreSQL CLI keeps its state
- **Postings and directory** live in index pages (part of F). They are read through shared_buffers (256 MiB, inside
  B) and the page cache (charged to the cgroup, the f·F share of the cap). Nothing of the CLI's routing state stays
  resident in a backend between queries.
- **Per query** (`native/cli/fork/cli_scan.c` `Prepare`, `cli_generation.c` `CliLoadGeneration` and
  `CliDecodeModel`), in a scan memory context deleted at the end of the scan: the raw model blob read from the index,
  the decoded model as float32 (both held until the scan ends; C-CLI keeps `model->raw`), the posting-chain directory,
  logits and the bucket ranking (one entry per bucket), the candidate array and the visible-TID hash (up to the search
  budget). The trainer runs out of process and is not part of an evaluation.
- So the query-time anonymous memory of a backend is transient and scales with the model: **about twice the model
  bytes** plus small per-bucket and per-candidate arrays.

## Model sizes (recorded shapes)
| Arm | Snapshot | Buckets (ledger) | Model floats | Model bytes | Query-time model copies (≈2×) |
|---|---|---:|---:|---:|---:|
| CLI (MLP 768→128→B) | 100K base 26364627 | 350 | 143,582 | 574,328 | ≈1.15 MB |
| CLI | 1M build 26375537 | 3,439 | 542,063 | 2,168,252 | ≈4.34 MB |
| C-CLI (centroids 768×B) | 100K base 26364628 | 330 | 253,440 | 1,013,760 | ≈2.03 MB |
| C-CLI | 1M build 26375538 (running; batch-20 ledger) | 3,426 | 2,631,168 | 10,524,672 | ≈21.05 MB |

## Against B
B = 318,783,488 bytes = DLI-best's peak anonymous memory in the 100K full-memory passes (50,348,032; measured) +
shared_buffers (268,435,456). The measured 100K peaks of the CLI arms were 49,938,432 (CLI) and 50,016,256 (C-CLI),
within 0.41 MB and 0.33 MB of B's anonymous component.

If everything else in the job's anonymous memory stays as at 100K, the larger 1M models add about **+3.2 MB (CLI)**
and **+19.0 MB (C-CLI)**, which would put their 1M peaks near 53.1 MB and 69.0 MB, **above B's 50.3 MB anonymous
component by about 2.8 MB (CLI) and 18.7 MB (C-CLI)**. That excess is taken from the page-cache share of the cap:
against the CLI f = ¼ share (F/4 ≈ 522 MB) it is about 0.5%; for C-CLI (F not yet known) it is of the order of a few
percent of its f = ¼ share. The other arms' 1M anonymous memory is also unmeasured; B was taken at 100K by design.

## Reading
- The PostgreSQL CLI does not hold its index state in anonymous memory, so the mechanism suspected in Qdrant's A14.2
  (model or CLI state resident outside the charged page cache) is bounded here to a few to ~20 MB per backend. No
  evidence suggests a failure like Qdrant's; the estimate does show that **B, measured at 100K, likely understates the
  1M query-time anonymous memory of C-CLI by about 19 MB and of CLI by about 3 MB**, so their capped evaluations would
  run with slightly less page cache than the nominal f·F.
- Every capped evaluation samples anonymous and shared memory separately (10 Hz) and records the peaks per pass, so
  the actual 1M anonymous peak of every arm will be measured and reported beside B.
- **No budget is changed.** Whether to keep the frozen budgets (and report the measured anonymous excess as a
  limitation) or to amend B before the 18 evaluations is the author's decision, to be taken before they are
  authorised.
