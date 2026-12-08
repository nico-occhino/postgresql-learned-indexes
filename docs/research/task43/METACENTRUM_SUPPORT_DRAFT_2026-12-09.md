# Draft report to MetaCentrum user support — 9 December 2026 (not sent; for the author)

**Subject:** Jobs exit within seconds with empty or missing stdout/stderr on zenon12 and zenon7

Hello,

three of our batch jobs ended within 1–18 seconds of starting, with exit status 1 and no output from the job script
itself: the PBS stdout and stderr files were either empty or not created at all. In each case the first execution host
was zenon12 or zenon7. Identical jobs from the same staged inputs completed normally on other nodes, including other
zenon nodes (zenon18, zenon28, zenon33, zenon54).

| Job | First (head) node | All nodes | Start (as `qstat -x -f` stime) | Walltime used | Exit | stdout / stderr |
|---|---|---|---|---|---:|---|
| 26375333.pbs-m1.metacentrum.cz | zenon7 | zenon7 | Mon Dec 7 16:15:29 2026 | 00:00:01 | 1 | empty |
| 26377809.pbs-m1.metacentrum.cz | zenon12 | zenon12, zenon54, haldan14, haldan3 | Tue Dec 8 00:03:12 2026 | 00:00:18 | 1 | empty |
| 26400002.pbs-m1.metacentrum.cz | zenon12 | zenon12 | Tue Dec 8 23:20:45 2026 | 00:00:01 | 1 | files not created |

The job scripts start with `set -eo pipefail`, change to a directory on /storage/budejovice1 and verify input
checksums; they write their first log line within seconds of starting, and none of these three produced it. We are
now excluding the zenon cluster (`cl_zenon=False`) as a workaround, since we found no documented way to exclude
single nodes.

Could you check zenon12 and zenon7 (for example storage mounts, scratch, or the PBS mom) around these times? We can
provide the job scripts and further job IDs if useful.

Thank you.
