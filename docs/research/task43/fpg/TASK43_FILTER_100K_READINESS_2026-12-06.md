# F-PG 100K rehearsal: stage review status — 6 December 2026

**No 100K filtered rows read; no stage sealed; no PBS submission.** The combined 2K native gate passed, but the end-to-end 100K driver is still absent. The draft PBS wrapper intentionally exits if `run_filter_100k.py` is missing. Submission is not ready and requires separate authorisation.

## Reviewable pins

| Item | Path or source | SHA-256 |
| --- | --- | --- |
| Combined native build manifest | `docs/research/TASK43_COMBINED_BUILD_2026-12-06.json` | `6ddbe959812f4fc3544665f4275656c798559f5a35b84b966040a6f6a9f6d07d` |
| Five-row local census | `docs/research/TASK43_CANDIDATE_CENSUS_2026-12-06.json` | `ea618c9dd8054a9672359dd17e39fdc01e60212763712075057603d9e0a0fe75` |
| Four-arm exact SQL check | `docs/research/TASK43_FILTERED_REQUEST_2K_2026-12-06.json` | `185fe72acf899493ae944ccdd093f43876f57304fb03ea8a7e2e8f0798495f08` |
| PBS wrapper **draft, not executable stage** | `native/dli/experiments/task43_filter_100k_draft.pbs` | `f317275876bb252beec5fcb67b554b5c3619187ac4ef619543802b8f20788abd` |
| Shared input-pin list | `docs/research/TASK43_FEASIBILITY_INPUT_PINS.json` | `86ba579b057d8567ed52ff80209f5385ac3472585fe80c44fdb6cf466f309718` |

The input-pin list names the shared corpus (`f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5`), W1 100K plan (`99bba940031e67d58d18855c63d80a53dd42b5d9a1620464188b78460631ba8d`) and W2 100K plan (`b8598ed9eeb274fab2a0cdf1f5db3810d619643aa79771b73a33a272f332e94f`). It is a source inventory, not evidence that a staged copy has been checked.

## Work before review of a sealed stage

1. Complete one runner that replays each shared plan batch into all four native arms, invokes verified E1 and DLI-best temporal maintenance, and proves plan live-ID hashes before queries.
2. Verify each consumed payload, query and stored-halfvec gold file against its plan manifest; require a separate exact PostgreSQL filtered oracle and the frozen tie rule.
3. Use the fixed scan settings and `L` in `../PREREGISTRATION_TASK43_DRAFT.md`, verify named ANN plans and per-request index/rerank counters, and stop on high-work candidate-coverage failure. Preserve every failed gate.
4. Build an immutable stage from a **pushed** code revision and the pinned combined native source; verify `inputs.sha256`, binary hashes, release flags and the driver in that stage. Run the independent archive validator on its output.
5. Measure rehearsal runtime and resource use, project the primary windows with the registered margin and split any projected window above 24 h. Send the exact stage, script and hashes to the author before requesting PBS submission.

The existing wrapper requests 8 CPUs, 96 GiB and 4 h, but that is a request ceiling, not a measured runtime projection. The local 2K fixture does not establish 100K candidate coverage, maintenance correctness or resource feasibility. The author-approved 6 December iterative-scan amendment is already committed before any 100K filtered rows are read.

## Temporal batch controller — 6 December 2026

Commit `a6975b64cf5bcb8e2f10f56dd4477a73186d8cf2` adds `task43_temporal_batch.py`. It applies checked single-node plan batches to E1 or DLI-best through the existing `compact` publication path, requires a training record when a new model is published, invokes native DLI-best temporal vacuum after deletes, and rejects heap live-ID or index posting-count disagreement before queries. Partial application poisons the disposable controller so a later batch cannot hide the failure. Four controller known answers passed; the related plan, COPY, filter-policy and request suite ran 19 tests with 18 passes and one expected native-runtime skip. This is **controller logic only**. It does not prove trained publication, Generic WAL recovery, model identity, candidate coverage or filtered G1 on a native PostgreSQL runtime. Those remain hard gates before the 100K rehearsal stage can be sealed. No 100K filtered rows were read for this step.

## Native trained-publication fixture — 6 December 2026

`task43/fpg/TASK43_TRAINED_PUBLICATION_GATE_2026-12-06.md` records a **PASS** on a disposable 6K `halfvec(768)` fixture using the combined source profile: one trained DLI-best level was published, generation advanced 1→2, a named Index Scan matched the exact top 30, and the same generation and 6,000-posting census survived an immediate shutdown and restart. The two small evidence JSON files are tracked with hashes. This closes the build-only-buffer gap for a **single local trained publication**, but it does not close the end-to-end 100K stream gate: repeated E1/DLI-best maintenance, W2 deletes, consolidation, shared payload/gold, all arms' counters and highest-work filtered coverage remain unverified. The local fixture's binary hash differs from the earlier combined-build hash and is identified separately; the eventual stage must gate its own binary.
