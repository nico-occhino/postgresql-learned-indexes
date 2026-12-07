# DLI-best M-PG replacement: launcher failure, 7 December 2026

## Observed outcome

26374549 exited 1 after 00:00:01, PBS whole-job peak 29,496 KiB. No M-PG
evaluation output or usable measurement was produced. Its input stage is
`$ROOT/a10-20261202/mpg-eval-dli-best-replacement-b52f515/`, source b52f515.
It remains a failed attempt; the original 26367090 remains author-cancelled,
not relabelled as a measured failure.

PBS recorded `PBS_O_WORKDIR` and output/error destinations via `/auto/...`,
while the submitted IN/BUILD arguments use `/storage/...`. The expected .o/.e
files are absent; `tracejob` could not retrieve a trace. Consequently the
exact historical failed shell line is **not proven**. No assertion about a
memory cap, query consistency or a database defect is justified by this exit.

## Independently reproduced launcher defect

Before checksums or the first progress message, the existing script compares
the text returned by `realpath` for PBS_O_WORKDIR and IN. Bind-mounted aliases
can name the same directory while returning different canonical strings.
The exact pinned R3 container was run with the same stage bound twice under
two flat aliases. The old guard rejected it, and the directory-identity
comparison accepted it. This is a confirmed launcher bug and is consistent
with the job's silent pre-checksum exit, but cannot conclusively reconstruct
the missing historical trace.

The repair uses `test "$PBS_O_WORKDIR" -ef "$IN"`: both paths must identify
the same directory; separate directories are still rejected. All stage
checksums and source-copy comparisons remain mandatory. An ERR trap reports
the failing launcher line. The one recorded retry sends stdout/stderr to
explicit storage paths so another early failure is diagnosable.

## Scope and verification

- Actual-image two-bind alias fixture: old guard failed, identity guard passed.
- Two shell-entry regression tests passed: accept an alias, reject an unrelated
  directory. PBS shell syntax passed.
- No native code, model, input, snapshot, knob, memory limit, sampler estimator,
  cache protocol or gate changed. The five admitted evaluations remain valid.
- Retry retains DLI-best knob 7000, 8 CPUs, 96 GB, 100 GB scratch and 4 h.
- This is a recorded infrastructure retry within the authorized recovery, not
  permission to change a treatment. If it fails again, preserve evidence and
  stop this recovery for author review; no silent further rerun.
- B and the 18 memory budgets remain unavailable until the sixth arm passes.
