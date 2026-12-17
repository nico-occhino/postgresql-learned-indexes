# Page reuse stops DLI-best after a vacuum publication, 16 December 2026

**Two B1 jobs failed: 26570760 and 26570761** (DLI-best, ArXiv W2, both orders), exit 1 in batch 2 with page reuse on:
`inconsistent temporal DLI drained buffer generation`. Both stay failed. Nothing was rerun. Their checksums verify.

**Cause.** With deletes, DLI-best publishes a vacuum generation. It keeps the insertion buffer and advances the generation.
Two checks in `dli_postings.c` assumed that the buffer came from the latest generation: one when a drained buffer is
retired, one when its pages are reused. The first stopped the next publication, and the transaction was aborted. No page
was reused wrongly.

**Why it was not found earlier.** The 10M check of 9 December and the synthetic gate were insert-only, so neither
published a vacuum generation. This corrects the protocol's statement that the sealed build contains a complete fix: for
DLI-best with deletes it does not.

| Runs | Affected |
|---|---|
| B1, DLI-best W2 | Yes |
| B1, E1 and all W1 runs; B2 rebuilds (W1) | No: they never publish a vacuum generation |
| Part A, all released results and all sealed Task 4.3 runs | No: page reuse is off |

**Fix, `0203ebd`.** Both checks now accept a buffer created in the current or any earlier generation. The checks on active
buffers, active levels, page owners and the fallback are unchanged.

| Local test of the fix | Result |
|---|---|
| Same failure reproduced before the fix, then 12 batches with 3,000 deletes each | Three vacuum publications, identical answers and work, unreachable pages 11,039 → 0 |
| Ten server kills during that run | 10 of 10 recovered with exact results |
| Crash-injection suites: page reuse (four levels), consolidation, vacuum, cleanup | All pass |
| Native suite and unit tests | 41 of 41 checks; 254 tests, 14 skipped |

**Proposed, not submitted.** Build `0203ebd` on the cluster, add the delete fixture to the synthetic gate, then rerun the two
windows with both settings on the new build. Windows, queries, budgets and the decision rule stay the same. The two W2
E1 and four W1 runs stay on the sealed build. The author decides.

## Author's decision, 17 December 2026: build the fix, test it, rerun the two jobs

Approved as proposed. Written before the build and before any rerun.

- **Build:** this commit, with the recipe of build 26570664. The DLI source differs from that build only by `0203ebd`.
- **Gate:** the synthetic gate of 16 December plus `tests/reuse_delete_fixture.py`, which publishes vacuum generations with
  page reuse on. The reruns start only if every part passes.
- **Reruns:** the same two windows as attempt 2, both settings on the new build, 12 h requests. The rows of attempt 1,
  including the complete "off" half of 26570760, are not used.
- **Disclosure:** in B1, DLI-best W2 uses a different build from the other three cells. Each cell still compares page
  reuse off and on within one build. No B1 result had been read when this was decided.
