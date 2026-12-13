# M-PG used-footprint sensitivity, 13 December 2026

**Frozen by the author on 13 December 2026 from 9c9e778. Four evaluations authorized. No retries or release authorized.** Post hoc
descriptive sensitivity motivated by the [W1 census](MPG_PAGE_LEAK_LIMITATION_2026-12-13.md).
Ask how latency and I/O change when the cap excludes index space inaccessible to
the search path. Change only the budget denominator. No repaired build, retraining,
new knob selection, extra control runs or confirmatory inference.

## Four independent capped evaluations

Restore the original stopped 1M W1 batch-20 snapshot afresh for each job.
Use the sealed 26336463 runtime, original M-PG settings, 256 MiB shared buffers,
frozen B = 423,067,648 bytes, original 1,000 test queries in their original order,
G1 answers, knob and timing boundary. Validate the release input manifest SHA-256
`510f7f946b2a4e7d5d1cecbd2e61df6b4078c6a1d2537c7708184feb7468e3c5`,
build checksums, snapshot digests pinned in tools/mpg_snapshot_census.sh,
segment hashes, F and the archived generation-201 census before use.

U = F − 8192 × (unclassified_unreachable_pages + reusable_pages).
Retain fallback, heap, catalog and all other original F bytes. Pending retirement
is zero. Compute ceil((B + f × U) / 1048576) once using integer arithmetic.

| Arm | Build job | Knob | U bytes | f | PBS MiB | Expected limit bytes | Released MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| E1 | 26375533 | 28000 | 3344565562 | ½ | 1999 | 2096103424 | 3114 |
| E1 | 26375533 | 28000 | 3344565562 | ¼ | 1201 | 1259339776 | 1759 |
| DLI-best | 26375534 | 20000 | 3344696634 | ½ | 1999 | 2096103424 | 3398 |
| DLI-best | 26375534 | 20000 | 3344696634 | ¼ | 1201 | 1259339776 | 1901 |

One AMD node per cell, 8 CPUs, 100 GB scratch SSD, capped PBS memory as above.
Require cl_zenon=False, cl_halmir=False and cl_turin=False. Match cluster and CPU
model across the four runs. Record hardware and any difference from original jobs.
Size walltime from prior windows before authorization, ×1.5 ≤ 22 h, never extend.
Use a fresh output namespace on plzen1 or vestec1-elixir after quota and EDQUOT
checks. Preserve the old stages, outputs and input lists.

## Gates and analysis

Require cgroup v1 memory and memsw limits both equal to expected bytes, page cache
charged, original eviction procedure and successful startup. Pass 1 cold, 2 and 3
warm. Require exactly one row per query 0–999 per pass, unchanged named plan and
agreement of answers with the original build, full-memory base and across passes.
Require completed gates, clean shutdown, exit zero and verified checksums.
Stop and report any failure including OOM or failed eviction. Preserve incomplete
attempts in the manifest, with no imputation, cap adjustment or automatic retry.

Use separate study mpg-used with complete, not_admitted, builds and evals as in
the released M-PG list. Reference the original base entries under base. Add
F_bytes, unread_bytes, U_bytes, snapshot_sha256, census_sha256, original_job,
cluster and cpu per evaluation. Keep original input and output hashes immutable.
For each arm, f and pass report queries, recall (sum of hits / 30000), consistent,
p50_ms, p95_ms (sorted client_ns at zero-based 500 and 950 divided by 1e6),
read_bytes, major_faults, cgroup_peak, limit, budget_mib and U_bytes.
Report unavailable optional telemetry as null. Show original and sensitivity
side by side at the same arm, fraction and pass, with p50 and p95 ratios
(sensitivity / original, null if denominator zero). Highlight warm pass 3.
No pooling, significance tests, new ranking or causal attribution. One snapshot
per arm and possible hardware differences limit interpretation. U is a proxy.

Require separate independent capacity confirmation for this addition. Each side
commits analyzer and output hashes before peer results are opened. Require exact
coverage and flags and 1e-9 relative numerical agreement before descriptive release.

## Execution record before submission

Use the original mpg-bdiag-46e1008 stage. Pin elmu1 to match the original
EPYC 9474F evaluations and verify actual CPU on admission. The slowest of the
six recorded E1 and DLI-best capped START-to-END intervals was 672 s. Retain
the original 4 h request to accommodate greater read pressure, with 1.5 ×
672 s well below that ceiling. Use plzen1 for outputs and logs. Independent
capacity confirmation for this addition remains pending before review.

## Author addendum, 13 December 2026, 22:08 UTC

Requested after submission and before inspecting sensitivity measurements.
For each arm and nominal fraction, report warm passes 2 and 3 separately in
the original and used-footprint runs. Add read_bytes_over_U = server_read_bytes
for that pass divided by the same arm's U_bytes. Show the raw bytes, denominator
and fraction. Use null if unobserved, retain zeros, and never sum passes or use
the cap as denominator. Use the existing server I/O boundary and unchanged gates.

The new cap removes the denominator bias from leaked and reusable pages. The
identical snapshot preserves the file-layout effect of the leak, including possible
readahead into otherwise unread pages. Only a rebuild on a fixed build would
remove that layout effect. For reads charged to the measured server process set,
total read bytes bound the possible contribution from leaked-page readahead.
A very small fraction limits its absolute scale relative to U. A large fraction
cannot distinguish useful reads, repeated reads and speculative reads. These
counters do not identify blocks or directly measure cache occupancy. No threshold,
new decision, altered estimator or attribution of excess latency is introduced.
