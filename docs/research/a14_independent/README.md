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
