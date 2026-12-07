# Independent A14 cross-check (A14_CROSS_CHECK_REQUEST.md, Qdrant side, 7 December 2026)

Own analyzers from the frozen A12, A10.2, A10.1, A10.3, C1 and A14 text; no Qdrant analysis code imported or read for
the estimators; no peer output opened before this side's output hashes are committed.

- `a14_1_independent.py` (A14.1), `a14_2_independent.py` (A14.2), `a14_4_independent.py` (A14.4, Family F-CLI 22) and
  `A14_INDEPENDENT.pbs`: committed `b29f91a` before the analysis; job 26365349 (8 CPUs, 96 GB, 12 h).
- `a14_3_independent.py` (A14.3, Family D-CLI 16): the independent A10.3 estimator (`../a10_3_independent/analyze.py`)
  with the D-CLI schedule and the EPYC 7543 rule. Row policies on the research server (from the Qdrant side,
  verified here on the gate archives): cluster rows `server_cli`, in-process reference rows `cli_budget`.
  `analyze.py` gained two module parameters, `PANEL` (default `test`) and `GATE_FILE` (default `gates.json`), whose
  defaults keep the A10.3 behaviour; its tests pass unchanged.
- **D-CLI pipeline smoke (not an A14.3 result).** On the passed 2-node gates 26347786 (CLI) and 26347789 (C-CLI),
  validation panel (64 queries), 128 resamples, with a smoke-only shim reading `elapsed_ns` from `rows.jsonl` (the gate
  runs have no `timed_rows.jsonl`): cluster vs in-process reference on work gives **R = 1.000000, 95% interval
  [1, 1]** for both arms, the known answer implied by the gates' 24,192/24,192 equal work rows. Latency differs
  (cluster/reference 1.10 for CLI, 1.37 for C-CLI), as expected between a 2-node server and an in-process run.

## Attempt 1: job 26365349 (stage `a14-independent-stage-b29f91a`, source `b29f91a`), 7 December 2026

Exit 1. Python 3.12.15, NumPy 1.26.4; the six known-answer tests passed in the job.

- **A14.2 complete.** `a14_2_independent.json` SHA-256 `9866ea1d9570c4ceadbbe0f788f662f1e798e103e1252b2057ea2a6bcbaf174c`.
- **A14.4 complete.** `a14_4_independent.json` SHA-256 `241d2f40ac14e5cede14187c4e61b44a8e95feb2766bf19f2a1b497d2577c969`.
- **A14.1 failed** at the second A8 run, before any output: "missing batch 0 mq". The W3 CLI runs are split by panel
  (one run per panel, marked `panel` in the manifest), and the analyzer expected all three W3 panels in one run, as in
  the DLI-type A8 runs. Fix: a run with a `panel` key is read for that panel only. No rule changes. A14.1 is rerun
  alone as attempt 2.

These hashes are committed before any Qdrant A14 output is opened.
