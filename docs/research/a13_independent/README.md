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

## Update, 23 December 2026: the frozen input list (before any A13 value was computed here or any peer output opened)

Request: Qdrant `crosschecks/A13_CROSS_CHECK_REQUEST.md` (`333d83d2e`). The request and `A13_ENGINEERING.md` E-9, E-14, E-24 were read; `a13_analyze.py`,
`A13.json`, `A13_descriptive.json` and the `analysis` directory were not.

- **Latency is the plain median.** A13.4 keeps "the primary's definition", which is "the median timed query latency" (section 4). The order statistic used until now
  comes from A14.5, which covers A10.2 and A14.2 only.
- **E-14:** the two windows without `SHA256SUMS` use the post-hoc hashes of `PBS_MANIFEST.json`. Every other `SHA256SUMS` must equal the hash in the input list.
- **A13.16** for E1 and DLI-best is recomputed from the full-search, control and parity rows. Two parts are taken from Qdrant's records, not recomputed: the
  other gates of `a13_accept` (also re-checked here from the rows) and the attribution of lost neighbours.
- **Added, descriptive:** mean maintenance seconds per batch, batches 1 to 20.
- **Known before the run,** from A13.16's own disclosure and the acceptance records: recall at budget 2,000,000 of E1 and DLI-best, and one IVF/5 window's times.

| File | SHA-256 (23 December, supersedes the hashes above) |
|---|---|
| `a13_independent.py` | `d9bc944c27fbac02b235cc474e56c83ab077d45561c076eb6b2101b4621a860a` |
| `test_a13_independent.py` | `fed7ebaa9c648a29c74b427eff1431e57f7f70f5b9e3e1b71dbe5d78f943ff3a` |

13 tests OK. The run is local; the inputs were copied from the cluster and their checksums verified.

**First run (output `3344f7cc...`), superseded:** the attribution check of E1 and DLI-best failed because this code expected `[0]` where Qdrant's record
has an empty list of unexplained rows. Only gate results had been looked at, no W, latency or ratio. Fixed with its test; nothing else changed.

**Output:** `A13_independent.json`, SHA-256 `892e0f10ce022126b4d0185ce7e801ff35d40d1761a0e4eaac3beae6da50097f`, all six arms pass their gates. Committed before any peer output was opened.

## Comparison with the Qdrant output, 23 December 2026 (opened after `8d9039b`)

Peer files of job 26716154, hashes equal to the request: `A13.json` `448276ec...`, `A13_descriptive.json` `919370ef...`. Script `compare_a13.py`, output
`compare.json` (SHA-256 `a844716567e2ba776ad4994967390ef2fbc3ee22dd0f0aac5daa18d434f18e1f`).

- **All 15 rows AGREE:** R, both intervals, per-batch X and Y with their kinds, batches, rejected resamples, and all nine decisions. Per arm and batch, W@0.90,
  latency and grid point agree too.
- **388 checks, one mismatch, explained:** HNSW's mean maintenance time, 404.266349 s here and 404.266367 s there (4.4e-8 relative). The request defines it as writes plus
  settle; the peer used the harness's `ingest_seconds`, about 0.02 ms longer per batch. With that field this side's four values equal the peer's to 1.5e-16.
  No rule was changed. The Qdrant side should name the field it used, or use the sum.
- **Taken from the peer, not recomputed:** the attribution of lost neighbours at batches 0 to 15 (A13.16 point 3) and the acceptance records' environment checks.

Release is the Qdrant side's step.

## CLI and C-CLI rows WITHDRAWN, 23 December 2026 (after the agreement above)

**The seven rows with CLI or C-CLI are not results and must not be cited.** The Qdrant side found the fault after both analyses agreed (A13 E-25, A13.17): the CLI
index held one Qdrant segment, 1,365,334 points, at every batch, while the collection grew from 10M to 100M. The other segments were scanned in full and not counted as work.

- **Checked here from the raw rows, both arms, all five evaluated batches:** at the largest budget (2,000,000) every query reports exactly 1,365,334 vectors scored, with recall
  0.9997 or higher and 9 to 75 segments. IVF/5 and HNSW's exact search report every live point at every evaluated batch.
- **This analyzer missed it.** W@0.90 was the same number (5,657) at batches 5, 10, 15 and 20, and that was not questioned. Agreement showed only that both sides computed the same from the same rows.
  The gates had no coverage check for CLI.
- **Families A-100M and B-100M are unaffected.** Neither uses a CLI row; E1 and DLI-best scored all 100,000,000 points in the full search of A13.16.
- **PostgreSQL's CLI at 100M does not have this fault.** One index covers the whole table, and at every evaluated batch `tools/pg_a13.py` (`members`) requires the
  index entries to equal the table rows, one by one. Window c passed this at 77,500,000 rows.
