# Independent A10 smoke analysis and A10.8 gate

**Validation smoke only, 3 December 2026.** This implementation was written from Qdrant `PREREGISTRATION.md` §§4–5, A2, A3, A10 and A10.8, pinned at commit `f61e5f6f1c136f8a6208c2166a474e1e511eba1f`, file SHA-256 `48c4029ec8f9921c38843ee355adf5379d2e551cc615e5b787e0aa2c461cbca9`. The Qdrant analysis and gate implementations were not read. No A10 primary result files were opened.

## Scope and limitations

The current command **accepts smoke paths only** and analyzes validation sets for batches 0–4. It does not yet assemble the split A10.1 primary windows or accept a frozen primary manifest. It is not ready for the two-analyzer primary agreement run; build and validate that adapter, freeze the input list and obtain the author's permission before reading test outputs. The gate here checks the A10.8/A3 monotone-work rule, not every separate archive, oracle or query-correctness gate. The smoke numbers are pipeline checks, not research results or verdicts.

The analyzer divides G1 hits by each row's `k_eff`, excludes empty-match batches, checks per-filter query completeness and consistent `k_eff`, finds the first batch-mean 0.90 crossing in knob order and interpolates measured work. It checks row and plan files against the smoke archive checksum manifest. It computes paired batch-stratified query bootstrap intervals with 10,000 resamples and seed 20261204, discarding a whole work draw when an included batch loses attainment. Latency uses the first full-panel grid point at target and paired median bootstrap. Family sizes are F-A 11 and F-B 44; A2 upper-bound directions and the 80% attainment label are retained. The W1 correlated filters are explicitly descriptive and carry no decision. The W2 0.003 selectivity is excluded from estimator comparisons under A10.7a, although its smoke rows remain useful for gate diagnostics.

For A10.8, every batch-mean work drop must be explained for every falling query by an increased exact-plan share or a previous widening; HNSW has no exception. The original unfiltered and s=1 sets use A3's static-LMI widening rule. Counts for plan switch and widening can overlap; they are not disjoint categories. The output also records whether each interpolated bracket contains an accepted filtered transition.

## Smoke evidence

| Archive | Workload / arms | A10.8 work gate | Expected examples |
|---|---|---|---|
| 26219235, old route | W1/W2, E1, DLI-best, HNSW, S-LMI4 | 8/8 pass; no unexplained mean-work drops | W1 S-LMI4, `val_ind_0.003`, batch 4, 32→64: 58 plan switches, also 58 widening restarts. W1 E1 and DLI-best batch 0 drops are widening restarts, including 64 falling queries at each recorded step. |
| 26226878, fixed route | W1/W2, E1 and DLI-best | 4/4 pass; no unexplained mean-work drops | W1 `val_cor_0.1`, batch 0, 1000→2000: 3 plan switches per arm; the same three also satisfy widening restart. |

These match the supplied expected examples. Ten thousand-resample outputs contain 65 old-route and 13 fixed-route comparison cells, including correlated descriptive cells; these are not primary decisions. For a concrete pipeline check, old-route W1 batch 4 `val_ind_0.003` produced W@0.90 of 75 scores for E1, DLI-best and HNSW and about 105.47 for S-LMI4; first-point bounds apply to the first three. This is a tiny validation fixture.

The first full smoke-analysis attempt failed at final output because a loop variable shadowed the CLI arguments (`AttributeError`); no JSON was produced from that attempt. The bug was fixed, the unfiltered and correlated paths and cohort checks were added, and fresh smoke-only reruns were performed. No primary data or decision threshold was used in those corrections.

## Provenance and reproduction

- Old-route smoke `26219235` manifest SHA-256 `a093bfd1e1b42deb7367db3a664b923c1cd4ed6bde5e4fd791ee3a9685b17a9a`.
- Fixed-route smoke `26226878` manifest SHA-256 `24113b1a00a5a79b3e008a62878b25e055c08ebbab341839bdfcd863a49e8de1`.
- Analyzer SHA-256 `d7be8ef423674a3503d4ea0303fd79bae087f7aa5bc59d9a2e378fd1b9656220`. MetaCentrum stage `a10-20261202/codex-analyzer/smoke-check-v5.YmjrxALJ`; Python 3.12.15, NumPy 1.26.4, one BLAS thread. No PBS job was submitted.
- Derived outputs: `old-smoke.json` SHA-256 `50914f7cce47e7af82b0092cc642065dead57cbe35d8a24c9e095ff630172f52`; `fixed-smoke.json` SHA-256 `7665bbc808dd5c555228746b81adc26b5771fa9b46da07b9f5bc36597fe5a48a`; `old-gates.json` SHA-256 `9de67e735ca0f1b0430aeb99edd97f7eeed1391d378ce5f9bcdc9bce22fe0e2e`; `fixed-gates.json` SHA-256 `0f6341a8a5e90a8a8bb87a8320c322266f87f0ff291d69afda8c2627f85286e7`.
- Eleven known-answer tests passed locally and on the target Python, including plan switch, widening, unexplained drops, HNSW restriction, interpolation, non-attainment, upper bounds, identical arms and deterministic rejected bootstrap draws.

From this directory, `python -m unittest -v test_a10_independent_smoke`; then invoke `python a10_independent_smoke.py <authorized-smoke-directory> <new-output.json>`. This requires NumPy and the explicitly permitted smoke directory; raw runs remain on MetaCentrum.

## Primary manifest adapter, 3 December 2026

The author authorized the primary analysis after A10.1 completed. The separate manifest adapter accepts the frozen 14-run input list, binds each archive checksum manifest and workload plan by SHA-256, verifies completion and oracle receipts, checks distinct cells and enforces the registered 20-batch test estimand. Its independent gate rechecks A10.8 while reading the archived rows. The frozen input list has SHA-256 `3f4d50c463bb29175f644ef7dd1d1478bfdba6ed9d226ca5146099a44cce7300`; it excludes the walltime-limited E1 run and includes the two replacement runs. This authorization supersedes the earlier smoke-only scope above; the original smoke command remains restricted to validation data.

Fourteen known-answer tests passed on MetaCentrum with Python 3 and NumPy 2.2.4. A local system-Python invocation could not import NumPy and did not run the tests. The analysis and its outputs remain on MetaCentrum; independent agreement with the other implementation is still required.
