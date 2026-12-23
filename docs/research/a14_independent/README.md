# Independent A14 cross-check (A14_CROSS_CHECK_REQUEST.md, Qdrant side, 7 December 2026)

> **DLI-best latency superseded, 23 December 2026.** The Qdrant runs behind it built a full hit for every scored vector (`materialize_topk: false`).
> The corrected rerun gives the same work and recall, but DLI-best is about 5x (W1) and 3x (W2) faster. In A14.1, DLI-best's search cost and every break-even with DLI-best must not be cited; A14.2, A14.4 and A14.3's own rows are unaffected.
> The rerun result is not released: the Qdrant side's second analysis is pending (Qdrant preregistration, A17). The agreement recorded here is about arithmetic and still stands.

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

## Comparison with the Qdrant outputs (opened after the hashes above were committed)

**A14.4 (Family F-CLI): AGREE.** Peer `A14_4.json` (job 26364106; its archive SHA256SUMS verified), SHA-256
`8d06460abb58b88d6bc7632d0766f1429ea359d4b052cb0b183587e14bfe1d90`. 22 rows; 1,078 values (R, ordinary and
Bonferroni intervals, decision, attained batches, rejected resamples, per-batch X and Y) plus 88 upper-bound batch
lists. Maximum relative difference **3.1e-13**; no mismatch; identical decisions (better 12, equivalent 3,
inconclusive 1, not decidable (upper bound) 6). All six A10.8 work gates pass here as well.

**A14.2 (memory): DISAGREE on 36 latency values, by an unregistered percentile convention; everything else AGREES.**
Peer `derived/a14_2_memory.json`, SHA-256 `c6a2315c1f953325755d8c2c4375e72ac97c37244f325146706f5795b0a9c306` (as in the
request). 130 values compared:
- **Agree exactly (relative difference 0):** F for both arms (recomputed here from the snapshots, and the footprint
  file), the knobs (CLI 20,000, C-CLI 7,000, recomputed from the build rows with C1) and their recall, B, every job's
  limit (ceil((B + f*F)/MiB) MiB equals the recorded cgroup limit in all six jobs), CPU model, peak RSS, the
  consistency check (3,000 of 3,000 in every job), per-pass G1 recall and major faults.
- **36 latency values differ** (p50 and p95, 3 passes x 6 jobs): maximum relative difference 0.073 (C-CLI f = 1,
  pass 1, p95: 184.94 vs 199.53 ms); otherwise <= 0.4%. The cause: this side used linear interpolation between order
  statistics, the peer uses the order statistic s[floor(p*n)] of the 1,000 sorted latencies (p50 = s[500],
  p95 = s[950]). Recomputed from the raw rows under the peer's convention, all 36 values match exactly (diagnostic,
  disclosed, not a correction). No frozen clause defines the percentile estimator (A10.2 and A14.2 say "p50, p95"),
  so the difference cannot be tied to a frozen clause; it needs a dated author decision on the convention. The A10.4
  check of A10.2 compared to display precision, where this difference would not show.
- **Input note:** for C-CLI f = 1 (job 26347798) the job's two peak-RSS records differ: `memory_passes.json`
  1,703,880 KiB (used by the peer and equal here), `eval.maxrss.txt` 1,702,452 KiB (0.08%).

**Author decision, 7 December 2026: the A10.2/A14.2 latency percentiles use Qdrant's convention**, the order statistic
s[floor(p*n)] of the n sorted latencies (p50 = s[500], p95 = s[950] for 1,000 queries). The analyzer's percentile
changed accordingly (`test_a14_2_independent.py`); A14.2 is rerun alone as attempt 3 under this decision. The dated
note in Qdrant's `PREREGISTRATION.md` belongs to the Qdrant side (read-only here).

## Attempt 2 (A14.1 only): job 26365505, source `192f556`

Exit 1. The 24 A12.1 cells completed; A12.2 stopped at W1 HNSW: that A11 run covers the whole panel and has no
`queries` key, which the analyzer required on every part. Fix: a part without `queries` covers 0:1000. A14.1 is rerun
as attempt 4 (attempt 3 was A14.2).

## Attempt 3 (A14.2 only, percentile convention of the author decision): job 26365876, source `552c8f1`

Exit 0; the eight known-answer tests passed in the job. `a14_2_independent.json` SHA-256
`2befd4d2237d4c1b0d4a663704e6f7bc85b38a23314c3e3f442b54d8bcd98bfe`, committed before this attempt's comparison.

**A14.2 after the author's percentile decision: AGREE.** Attempt 3 (`2befd4d2…8bfe`) against the peer
`a14_2_memory.json` (`c6a2315c…c306`): 120 values (F, knob and its recall for both arms; B, expected and recorded
limit, CPU, peak RSS, consistency checked and mismatches for the six jobs; per-pass G1 recall, p50, p95 and major
faults), maximum relative difference **1.2e-16**, no mismatch. Attempt 1's 36 latency differences are fully
explained by the percentile convention, now fixed by the author's decision. The input note on job 26347798's two
peak-RSS records stands.

## Attempt 4 (A14.1 only): job 26366190, source `b3ed24f`

Exit 0; the known-answer tests passed in the job. `a14_1_independent.json` SHA-256
`ce4569da37425139bf54172b699fe24f288128aa9b00be9d97d097eb64a9d6c6`, committed before the A14.1 comparison.

**A14.1: AGREE.** Attempt 4 (`ce4569da…d6c6`) against the peer `A14_1.json` (job 26333985; its archive SHA256SUMS
verified; SHA-256 `1b5e613c…7706` as in the request): 366 values — 24 A12.1 cells (batches; R@50K mean, min, max and
kinds; batches attained; G1 and source-gold recall and scored work at the W@0.90 grid point), 8 production-path cells
(SC, MC, parts and per-part MC, AC at the 7 QF values, QPS, IPS, DPS) and 12 break-even rows (QF* and reading; the peer
writes "never cheaper" without the X name). Maximum relative difference **4.0e-15**, no mismatch. The peer's
production cells also carry `mean_W`, which is not in the request's comparison list and is not computed here.

## Report back (A14_CROSS_CHECK_REQUEST.md), 7 December 2026

| Part | Verdict | Values checked | Max relative difference | Mismatches |
|---|---|---:|---:|---|
| A14.1 (A12 for CLI arms) | **AGREE** | 366 | 4.0e-15 | none |
| A14.2 (memory) | **AGREE** (under the author's percentile decision) | 120 | 1.2e-16 | none; attempt 1 differed on 36 latencies by the percentile convention, since fixed |
| A14.4 (Family F-CLI) | **AGREE** | 1,078 + 88 upper-bound lists | 3.1e-13 | none; identical decisions |
| A14.3 (Family D-CLI) | **AGREE** | 720 values, 688 labels | 4.0e-14 | independent job 26413368; peer A14_3.json `afce003c…22bd` (job 26412201); every decision identical |

Attempts, all disclosed above: 1 (all three; A14.1 failed on per-panel W3 runs), 2 (A14.1; failed on whole-panel A11
parts), 3 (A14.2; percentile convention per the author decision), 4 (A14.1). No correction changed a frozen rule:
two were input-layout fixes in this analyzer, one followed the author's dated percentile decision. Input note: job
26347798's two peak-RSS records differ by 0.08%.

## A14.3 admission smoke, 7 December 2026 (no family value computed)

`a14_3_admit.py` (SHA-256 `0af2005ad154455dc80aa303e0c6ca064db5a350810fd43596006382770ad092`) is this side's admission of
the CLI and C-CLI runs, written from A10.3/A14.3 and `../a10_3_independent/admit.py` (not from Qdrant's gate code): the
plan ledger, checksums, gates.json, COMPLETE.json, every work row's panel, policy (`server_cli`) and k, the full grid per
query, the exhaustive grid point (2,000,000) as known answer, and timed rows forming the same grid. Smoke on the 10
A14.3 runs complete at the time (CLI S = 1 parts 125–1000, 26364109–15; CLI S = 2 parts 0–375, 26364116–18), on
MetaCentrum: **all 10 pass**, each with 47,250 work rows and 2,625 known-answer rows, every node AMD EPYC 7543. Output
`$ROOT/a10-20261202/a14-3-independent-smoke/smoke.json` (SHA-256 `1b1150fcc97094258cc4b8eca60867010a4c94ff44909e2841a11736ee935c3f`).
The full admission (`--inputs`) checks the 40-run design (CLI and C-CLI: 8, 8 and 4 parts at S = 1, 2, 4) and the query
coverage; the family is computed only on the complete input list.

## A14.6 batch-range parts and recovered runs, 8 December 2026 (no family value computed)

Qdrant's A14.6 (`c6a38f171`) admits six S = 2 runs that hung in persist (post-hoc checksums, `RECOVERY.json`, kind
"persist hang"), 26364119 for batches 0–16 only, and the resumed part 26394660 for batches 17–20; input entries
carry `"batches": "lo:hi"`. This side now honours that: `a14_3_independent.load_cli_arm` reads, per batch, only the
parts whose half-open batch range covers it, requires their query ranges to partition the panel, and never opens a
batch outside a part's range (26364119's half-written batch 17 is not read); `a14_3_admit.py` checks only a part's
batches, accepts `RECOVERY.json` in place of `COMPLETE.json` and records its kind, and checks the 40 + 1 design. The
A10.3 estimator file is unchanged. Admission smoke on MetaCentrum over every finished run except 26364119 and the
resumed part (not yet present): **39 of 39 pass** (33 complete, 6 recovered "persist hang").

## A14.3 independent run submitted, 9 December 2026

Qdrant published `a14_3_inputs.json` (41 runs; SHA-256 `50a5fdfd056791895115fb1d3f5bef128a37876f878cded6df192f1fcf182d9b`,
verified on this side) and its analysis 26412201 (output hash `afce003c…22bd`, **not opened**). Job **26413368**
(`A14_3_INDEPENDENT.pbs`: admission with `a14_3_admit.py`, then Family D-CLI with `a14_3_independent.py` on the A10.3
estimator; HNSW from `a10_3_inputs.json` `fa2f5e2a…1484`; policies `server_cli`), stage
`$ROOT/a10-20261202/a14-3-independent-<commit>`. Its output hash is committed here before Qdrant's A14_3.json is
opened.

**A14.3 independent output (job 26413368, exit 0, 08:18 UTC 9 December; committed before Qdrant's A14_3.json is
opened).** Directory `$ROOT/a10-20261202/a14-independent/a14-3-ec38483434aa-26413368.pbs-m1.metacentrum.cz/`; tests OK.
Admission: 41 of 41 runs pass (A14.6 recoveries and the 26364119 / 26394660 batch split included).

| File | SHA-256 |
|---|---|
| `a14_3_admission.json` | `edfc0c75f38f5c76827549a8eac01cc1b4e4e8d5cede1e5c3b5919cd44b8b877` |
| `a14_3_independent.json` | `7da279efa30d13b9298b4c170c614b13240473a9212fc0fdce69591634603071` |

**A14.3 comparison, 9 December 2026: AGREE.** After the output hashes above were committed, Qdrant's `A14_3.json`
(`$ROOT/a10-20261202/analysis/a14-3-37ff3729ca47-26412201.pbs-m1.metacentrum.cz/`, SHA-256 verified as announced,
`afce003c44b46df78ce36dd47107ba65fb43c99737c7fb5d2e965be93d7022bd`) was compared with `compare_a14_3.py`: 16 of 16
rows; 720 numeric values (R, ordinary and Bonferroni interval endpoints, per-batch X and Y) agree within 1e-9 relative,
largest difference 4.0e-14; 688 labels (per-batch value kinds, batches, attained counts, decisions) identical; no
mismatch. Comparison output `a14-independent/a14_3_compare.json` (SHA-256
`a7c19d5c04741b17779a66822a6fb66ca8bb495865776213ed9d93789dbd36f3`). One attempt.
