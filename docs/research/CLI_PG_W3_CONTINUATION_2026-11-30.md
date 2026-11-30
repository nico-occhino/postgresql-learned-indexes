# PostgreSQL CLI W3 continuation, 30 November 2026

PBS accepted eight continuation windows at 15:00–15:01 CET. At the
post-submission check all eight were queued. Five sealed windows await
capacity under the eight-job PostgreSQL limit. Each requests 8 CPUs,
96 GiB of RAM and 60 GiB of node-local SSD scratch. No walltime extension
was requested.

A1 records the author's 30 November approval of the killed-arm rule
(`f53848c`). A2 and its checksummed execution manifest were pushed in
release `014f3093c6749792715024f11463d017903529be` before submission.
The projection uses the slowest observed cost per unit of work for each
arm across the accepted receipts, charging a 2× host allowance to the
faster W3 observations. It includes full-prefix replay and applies a
1.5× margin and rounds up to whole hours. CLI and CLI-I each split two
windows. All three C-CLI windows retain their original bounds.

| Arm | Evaluated batches | Projected hours, before margin | Requested hours | PBS job or status |
|---|---|---:|---:|---|
| CLI | 9–11 | 12.52 | 19 | 26159685 |
| CLI | 12–13 | 9.12 | 14 | 26159687 |
| CLI | 14–16 | 12.79 | 20 | 26159690 |
| CLI | 17–18 | 9.41 | 15 | Staged |
| CLI | 19 | 6.14 | 10 | Staged |
| CLI-I | 9–11 | 13.09 | 20 | 26159686 |
| CLI-I | 12–13 | 9.54 | 15 | 26159688 |
| CLI-I | 14–16 | 13.42 | 21 | 26159691 |
| CLI-I | 17–18 | 9.86 | 15 | Staged |
| CLI-I | 19 | 6.40 | 10 | Staged |
| C-CLI | 9–13 | 14.00 | 21 | 26159684 |
| C-CLI | 14–18 | 14.06 | 22 | 26159689 |
| C-CLI | 19 | 4.97 | 8 | Staged |

The 13 stages request 210 node-hours in total. Independent stage
verification covered both checksum manifests, input closure and the
release, arm, seed, b_max and batch scope. The verifier hashed 206
distinct files, counting hard-linked copies once. The sealed
`jobs.json` SHA-256 is
`71cf2d5307769af9f0d737d4693850a87301398d6a9eac2c22d2aeea34279197`.
All 67 offline tests passed before the release. The post-run independent
validation and archive gates still apply.

The submission receipt SHA-256 is
`a396c8c9e782722986c88a9c4228a84d004c10c7c7531a54cb8940f2b4aea8a2`.
The 15:00:50 CET reservation snapshot SHA-256 is
`2cd97f324ed94f2d42b6dac0e7645acc531903a7271e43c4d3dda02893462ec4`.
It contains 42 planned reboot reservations overlapping the 22-hour
horizon at submit time. Potential overlaps include zenon36 at 18:13,
zenon6 at 18:21 and zenon19 at 18:37 on 30 November, all CET.
There were no assigned execution hosts at the verification checkpoint.
Recheck the reservation list for the actual hosts once PBS places the
jobs and refresh it before releasing the five pending windows.

W1 CLI and C-CLI passed in jobs 26131252 and 26131253. W1 CLI-I is
missing from the replication by design under frozen Option A. The
cross-engine CLI comparison addendum follows W3 completion.

## Independent replay correction, 30 November 2026

The author confirmed that windows are independent full-prefix replays.
Two scheduler dependencies had been added while jobs 26159690 and
26159691 were queued. PBS later showed both jobs running since
15:15:59 CET with the dependency attributes still displayed. The
installed qalter rejected the dependency-clear requests with
`illegal -W value`. Neither job was restarted. The five pending
windows use the sealed stages and submit without a dependency when
capacity becomes available.

Preregistration A3 was committed at `85e548e` while all eight submitted
continuation jobs were running. After completion, run the boundary
audit on MetaCentrum from the repository root and supply the 16 accepted
W3 archives (three initial windows and thirteen continuations):

```bash
python -m native.cli.experiments.audit_w3_boundaries \
  --execution-manifest docs/research/CLI_PG_W3_EXECUTION_WINDOWS.json \
  "${w3_archives[@]}" > w3_boundary_comparison.json
```

The release logs model SHA-256, the preparation digest, population
per bucket, allocated bucket count, generation, live-ID SHA-256 and
maintenance decisions. It does not log canonical per-bucket
membership hashes. The preparation digest includes the model,
directory and visible postings as well as the relation locator,
block anchors and heap TIDs. Report digest equality separately
from comparisons of the logged logical fields. A physical-token
difference alone cannot identify training nondeterminism, and
matching population counts cannot establish identical membership.

For the cross-engine addendum, label W1 CLI-I
“not run in PostgreSQL (frozen Option A)”.
