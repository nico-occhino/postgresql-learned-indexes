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
