# Independent A13 (100M) analyzer — PostgreSQL side

Written on 7 December 2026 at the Qdrant session's request, from `PREREGISTRATION.md` A13–A13.10 (with §4–§6, A2,
A3.3, A14.5 and C1) only. **Qdrant's A13 analysis code and any A13 output were not read.** The estimator, bootstrap and
bound rules are those of the A14 independent analyzers, which agreed with the Qdrant side (A14.1, A14.2, A14.4).

| File | SHA-256 |
|---|---|
| `a13_independent.py` | `55dfd834a48879185edec6f3701a7109cf9bc2605a7f50f551b4e6f684c955e4` |
| `test_a13_independent.py` | `2e7fa392ac86670175585ee54ab5f73966fd077a58028bb6cac33f560060e600` |

These hashes are committed **before** any Qdrant A13 output exists or is opened.

## What it computes

Families A-100M (size 1, §5.1), B-100M (size 4, §5.2 on work and latency against HNSW and IVF/5) and CLI-100M (size 4,
R(CLI, Y) on work for Y in E1, DLI-best, IVF/5, HNSW, verdicts as Family B), plus the exploratory R(C-CLI, CLI) on
work (interval, no decision). Estimand batches {5, 10, 15, 20}; batch 0 descriptive. W@0.90 under C1; latency at the
first grid point reaching 0.90, order statistic s[⌊n/2⌋] (A14.5 convention); paired batch-stratified query bootstrap,
10,000 resamples, seed 20261204, a new generator per comparison; A2 bound rule; 80% attainment rule. Gates re-checked
from the rows: completeness, known answer, native = control, monotone work with the A3.3 restart, timed rows = work rows.
The docstring states every rule.

**Points to compare first if the analyzers differ** (choices the protocol leaves implicit): the latency median as
s[⌊n/2⌋] (A14.5 is written for A10.2/A14.2), a resample discarded whole when a used batch is not attained, and the
policies read per arm (E1 `mdn_code`, DLI-best `proportional_native`, HNSW `hnsw_ef`, IVF/5 `static_nprobe`, CLI
and C-CLI `cli_budget`; overridable per input entry).

## Tests

`test_a13_independent.py`: 8 known-answer tests on synthetic run directories (C1 boundary, interpolation, upper
bound, order statistic, the bound rule, planted family decisions, windows joined across directories, duplicate batch
and checksum mismatch rejected, each gate tripped). All pass.

**Format check (not a result).** On MetaCentrum, without copying rows off the cluster: the released 1M W1 primary runs
(seed 20261201; DLI-best, E1, HNSW-16, IVF-10000 standing in for IVF/5; no CLI rows), estimand batches 5, 10, 15, 20,
200 resamples. Every input loaded and checksummed, every gate passed for all four arms (one accepted A3.3 widening
restart for IVF), 18 s, 1.1 GB peak. Directory `$ROOT/a10-20261202/a13-independent-format-check/`:

```
55dfd834a48879185edec6f3701a7109cf9bc2605a7f50f551b4e6f684c955e4  a13_independent.py
91538108474d237cebe0fcfbdce60e7bcf8b9eb58df2af29a8e4bff678c9deac  out.json
0bd9fcb46bcdace4aede467406c3c8937ca8931f7960a738a31eac194a10d922  a13_format_inputs.json
```

## Use

```
python3 -I a13_independent.py --root $ROOT --inputs a13_inputs.json --output A13_independent.json \
  --expect-inputs-sha256 <hash from the request>
```
The run uses 10,000 resamples and belongs in a PBS job (memory scales with the rows loaded); its submission needs the
author's authorisation. Agreement: every value within 1e-9 relative and identical decisions (A9.6d / C1 rule).

## Update, 8 December 2026: the published input format (before any A13 input exists)

At the author's request (via the Qdrant session) the analyzer now takes Qdrant's announced `a13_inputs.json`: one entry
per admitted window part `{arm, path, batches "lo:hi", cpu, admission "A13 gates passed"}`; an arm's parts must
partition batches 0:21 (gaps and overlaps rejected) and each part contributes only its range. New per-part gates: the
ledger (`run/batches.jsonl`) against the plan's live count and live-set SHA-256 (`--plan`, `--plan-sha256`), and
`RESUME_OK after_batch=<lo-1>` for a part with lo > 0. The arm is `IVF5` (`IVF/5` accepted). Exploratory rows added:
R(C-CLI, CLI) on latency and R(CLI, Y) on latency for each Y (no decision). The estimator, families, bootstrap and
decision rules are unchanged. Again written from `PREREGISTRATION.md` (§A13, A13.6a, A13.10, §5–§6) and the input
description only; Qdrant's `a13/a13_analyze.py` was not read.

| File | SHA-256 (8 December, supersedes the 7 December hashes above) |
|---|---|
| `a13_independent.py` | `5b8ea4dd3aaba8e5b200227ceffbd5d19f9d03eb3dbb0e8c76d1c1bf34d3dad6` |
| `test_a13_independent.py` | `8abfb124248fc3acb6d80697b39e4671fa4497ae6994a1aff34a92183887c210` |

Tests: 8 pass, including the part partition (gap, overlap, short coverage rejected), the resume log, the ledger
mismatch and admission. These hashes are committed before any A13 input or output exists.

## Update, 11 December 2026: manifest admission and E-9 (before any A13 output is opened)

Written from PREREGISTRATION.md §A13 through A13.13, `a13/A13_ENGINEERING.md` (E-1 to E-9) and
`results/RESULTS_A13_SCALE_100M.md` only; `a13/a13_analyze.py` and every A13 window output were not read. Row formats
of work rows and ledgers checked against the A13 parity and pilot runs (`$A13/runs/a13-parity-*`, `a13-pilot-*`);
those runs have no timed pass, so the timed-row file (`timed_rows.jsonl`) and its fields are those of the same
harness's A14 runs (analysed and agreed earlier).

- **Inputs:** `a13_independent.py inputs --manifest PBS_MANIFEST.json --runs $A13/runs --output INPUTS.json` lists the
  window parts `a13-window-<ARM>-w<lo>-<hi>-<job>/run/` (batches lo ≤ t < hi). A part is admitted when its manifest
  outcome starts with COMPLETED and records exit 0; a job named as replaced ("RERUN of <job>" or `rerun_of`), deleted,
  failed or unfinished is listed under `excluded` with its reason. The row gates (ledger, resume, completeness, known
  answer, monotone work, timed = work) are re-checked from the rows as before; an arm's admitted parts must partition
  batches 0:21.
- **E-9:** CLI and C-CLI are timed only at the W@0.90 grid point (first budget meeting C1 on the batch's work pass);
  timed = work and the latency are read at that point only. C-CLI window 1 (26446623), which timed every budget, is
  read at the same point.
- **A13.13:** CLI and C-CLI W values at the first grid point are A2 upper bounds (the general A2 rule; a bound on X
  keeps only "better", bounds on both give "not decidable (upper bound)").
- **Families unchanged:** A-100M (1), B-100M (4), CLI-100M (4), exploratory R(C-CLI, CLI); batch 0 descriptive;
  estimand batches {5, 10, 15, 20}; C1 exact rule; 10,000 resamples, seed 20261204.

| File | SHA-256 (11 December, supersedes the 8 December hashes above) |
|---|---|
| `a13_independent.py` | `3f9162e385b34edbf4493f8171c3219542c785128c906fc80a3d9817c9ad21e9` |
| `test_a13_independent.py` | `f19e5cf280ae0b83ce8cb5416a27f2e19ca3fbfad02c06bbcdb93f9ad01702ce` |

`python3 -m unittest test_a13_independent`: 11 tests OK (the 8 earlier ones plus E-9 timing at W@0.90, an
all-budgets C-CLI part read at W@0.90, and manifest admission / exclusion / replacement, with planted answers).

## Update, 16 December 2026: A13.16, the known-answer gate at 100M (before any A13 output is opened)

Source: `PREREGISTRATION.md` A13.16, Qdrant commit `4ac52ae93`, frozen by the author on 16 December. The file layout
comes from `a13_fullcheck.py`, `a13_fullcheck.pbs`, `a13_accept.py` and `A13_ENGINEERING.md` (E-17, E-18). `a13_analyze.py`
and every A13 output stay unread. The recall values quoted in A13.16 and E-17 were seen here with the rule.

Budget 2,000,000 is not a full search at this scale. For E1 and DLI-best, where that budget is below the live count:

| Condition | How it is checked here |
|---|---|
| Batch 20: full search at budget 200,000,000 | Recomputed from the replay's rows: topology, live count, every point scored, recall ≥ 0.999, window rows reproduced in all fields but the time |
| DLI-best, batch 20: native equals control | Recomputed from the control rows, on the window's grid |
| Every lost neighbour explained, every evaluated batch | Recomputed from the window rows and the plan's gold and tie files |
| 1M parity run complete, recall 1.0, same binary | Recomputed from its rows, ledger and binary hash |
| Provenance and stored-vector read-back | Taken from the `a13_accept.py` record, whose hash the input list must name |
| All other row, ledger and resume gates | As before |

- Batches 0, 5, 10 and 15 are listed under `accepted_without_gate4`, and for DLI-best under `gate5_not_run`.
- A failed or missing condition fails the arm. Its comparisons then say "failed gate" and carry no decision.
- HNSW, IVF/5, CLI and C-CLI keep their gates. Grids, families, estimator and bootstrap are unchanged.
- **New input needed from Qdrant:** an `a13_16` entry per arm with the replay, the parity run, and the acceptance record with
  its SHA-256. The analyzer's docstring gives the format.

| File | SHA-256 (16 December, supersedes the 11 December hashes above) |
|---|---|
| `a13_independent.py` | `b62322eba8ed00d4142e61d6b048c913f079b4ee44c68290fbedc4d34bae51c6` |
| `test_a13_independent.py` | `e2db0cc4a60ef49196d14685fb61877c91bd1d2307b9db898a386004d82899b9` |

Tests: 16 pass. The five new ones plant one defect for each of eleven cases, and check missing evidence, an altered
record, the "failed gate" outcome, and that CLI keeps its own gate.

**Input layout confirmed, 17 December 2026.** Qdrant prepared the `a13_16` section in `7cb52f852`
(`a13/a13_16_inputs_pending.json`). Checked against the files on the cluster, names and field names only:

- `$ROOT` is the A13 output folder that holds `runs/` and `state/`. The analyzer replaces `$ROOT` everywhere with one
  `--root`, so the `runs` entries must use the same root. The plan has its own `--plan` option.
- All eight admitted windows and both parity runs list every file that the rule reads in `SHA256SUMS`. Both acceptance
  records match their hashes and name exactly those windows. The plan holds the gold and tie files for all five batches.
- `full/rows.jsonl`, `full/topology.json` and `control/rows.jsonl` are where the analyzer looks. `control/topology.json` is not
  read. Both full searches have since finished (26570653, 26570654). Their archives were checked the same way: checksums, file
  layout, policies, budgets (2,000,000 and 200,000,000; control on the 18-budget grid) and row counts are as expected.
  Their verdict files were not opened.

No recall, work or latency value was read. The code and its hashes are unchanged.
