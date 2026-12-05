# Independent A10.3 Family D analyzer

Status: seven synthetic known answers and the admitted HNSW S=1/S=2 smoke passed. This is a pipeline check, not an A10.3 result or a comparison with Qdrant's derived output.

## Frozen sources

- Qdrant `research/dli/final_benchmark/PREREGISTRATION.md`, commit `f75826fdce9d725326ded8def437367d96d8ea1b`, SHA-256 `98f3146d519bd9cb207f2ce1c1cb65e40bbe8bd1e3a2b4eecfd154d5805f9ce7`: §5.2, A2, A10.3, A10.3a, A10.3b, A10.4 and C1.
- Read-only reference `research/dli/final_benchmark/a10/a10_3_analyze.py` at the same commit, SHA-256 `982647d131bab80e860c5c735433f698956760ab301301aa057a749d144e63d3`; gates `a10_3_run_gates.py`, SHA-256 `5168ccb5db2d3013f446f6e37368d402e00e365dab93dc4de913e65cd2fd1e2d`.

The implementation imports neither Qdrant analyzer nor gate code. A manifest lists admitted run directories and disjoint query ranges. It verifies consumed row-file hashes and each archive's gate file before reading rows; it does not admit a run merely because a PBS process exited 0. Old A10.3 scripts can leave `FAILED.json` in phase `persist` after successful gates. The final input list remains the Qdrant side's admission decision.

## Estimator

The fixed Family D schedule is 18 rows: for each S=2,4,8, the two same-arm S-versus-1 contrasts and the DLI-best/HNSW same-S contrast, each for work and latency. S=8 stays `not run` if no admitted run exists. Query-range parts are merged by `(batch, budget, query)` before choosing a grid point. A full panel contains exactly 1,000 disjoint query IDs. Search budgets are positive; HNSW's budget-zero exact row is a known-answer gate, not a selectable ANN setting.

C1 selects the first budget whose integer G1 hits satisfy `10*S_hits >= 9*30*n`. W@0.90 interpolates mean scored work between the preceding and crossing points; a first-point crossing is an upper bound. Work is the run's per-query `scored_total`, already summed over shards. Latency is the median `elapsed_ns` in `timed_rows.jsonl` at the first qualifying full-panel budget, held fixed during latency bootstrap. Batches 1–20 are eligible. The ratio is mean per-batch X divided by mean per-batch Y.

The §5 paired, batch-stratified query bootstrap makes 10,000 resamples with seed 20261204. Unlike the primary W1W2 family stream, A10.3's frozen `a10_3_analyze.py` constructs a new seeded RNG for each `(X,Y,metric)` comparison; this is the stream order used here. For work, a resample losing attainment in any used batch is rejected as a whole and stops consuming later batch draws. For latency, the full-panel knob is held fixed and no resample loses attainment. Ordinary 95% intervals decide under §5.2; fixed Family D size 18 determines the reported Bonferroni interval. A2 conservatively handles upper-bound cells. A work-only HNSW verdict is not reported as a standalone superiority claim.

Run the local known answers with `python -m unittest -v test_analyze.py`. Run the smoke only on MetaCentrum with the two admitted HNSW runs named in `hnsw_smoke_inputs.json`, `--resamples 128`; the 10,000-resample full analysis waits for the admitted `a10_3_inputs.json` and agreement run. No raw run output is copied locally.

## HNSW S=1/S=2 pipeline smoke, 5 December 2026

The two named HNSW archives' `gates.json` report 21 complete batches, exact known-answer minimum 1.0, positive work counters and `pass=true`. The first-generation script also left `FAILED.json` in phase `persist`; its data were admitted under the separately recorded A10.3 cleanup-fault rule. This smoke independently verified the consumed row files and gate files against each archive's `SHA256SUMS`; it did not treat the job exit marker as admission.

The staged analyzer SHA-256 is `72b1b0b871989dbef2e9d9a766c70c9a8f22b2efaeb77aa270221c8c3d5b50fc`, the small input manifest SHA-256 is `b60c5a6a33280cf58c71a6308dc37931ff3e9cd7e45148784035510088bfb48a`, and the derived output under `a10-20261202/codex-analyzer/family-d-hnsw-smoke-2ab65f8/` has SHA-256 `aba819d4a8cb327fb80b4db67d3e1a870570aae71340e670de272170d50acc50`. On the 128-resample **pipeline check**, exactly the two HNSW S=2 versus S=1 cells were computed, both over 20 eligible batches with no rejected resample; the other 16 fixed-family cells were `not run`. Both computed cells received the A2 label `not decidable (upper bound)`. Their point estimates and intervals are intentionally not interpreted as A10.3 findings: the smoke uses 128 rather than 10,000 resamples and lacks the final admitted input list and peer agreement.

After the smoke, a separate local test found and fixed an A2 edge case: a `<80%` attained descriptive cell remains descriptive even when both arms have first-point upper bounds. The two smoke cells attained all 20 batches, so this code change does not alter their labels. The final agreement run must stage the later committed analyzer and record its new hash.
