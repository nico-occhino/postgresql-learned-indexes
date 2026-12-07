# Task 4.3 process I/O accounting — local fixture

`task43_process_io` captures `/proc/<pid>/io` `read_bytes`, `/proc/<pid>/stat` major faults and process start time for an explicitly supplied set of PostgreSQL processes. It keeps major faults (events) separate from bytes read, checks the start time twice during each snapshot, and computes deltas only when the process identities and nondecreasing counters match. Missing processes, duplicate IDs and missing or malformed counters fail closed instead of silently understating work.

This utility does not discover the complete process set; the benchmark driver must establish and check that set and treat changes as a failed measurement. Per-process counters do not capture every shared page-cache or I/O attribution effect. These counters are not index-only memory or disk traffic measurements, and no cgroup enforcement or memory-base measurement follows from these local tests.

Verification: `python3 -m unittest -v tests.test_task43_process_io tests.test_task43_memory_budget` covers two-process aggregation, missing and malformed inputs, process identity changes, decreasing counters, budget rounding and configured cgroup-limit checks. It is not a MetaCentrum measurement.

A local real-procfs smoke also passed: the current Python process was snapshotted twice and its stable identity and nonnegative deltas were checked. It does not validate multi-process PostgreSQL discovery or provide experimental I/O measurements.
