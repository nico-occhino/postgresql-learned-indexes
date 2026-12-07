# F-PG timing attempt 26327337 — startup failure

**Failed before data. No timing projection is available.** PBS reports exit 1, elapsed 00:00:02, on eluo1-3. Whole-job reported memory was 118,380 KiB. No PostgreSQL server started and no update, filtered query or training ran.

The immutable stage's source, runtime, wrapper, config, source-commit and binary manifests all passed their checksums, including each of the three native libraries. `initdb` then invoked the bundled `postgres -V`, which failed:

```text
libm.so.6: version `GLIBC_2.43' not found
libc.so.6: version `GLIBC_2.43' not found (required by bundled libpam.so.0)
```

The Ubuntu 26.04 runtime was copied from WSL and launched directly on the older compute-node userspace. This packaging omitted the matching container boundary used by the accepted R3 PBS harness. Setting `LD_LIBRARY_PATH` for the packaged support libraries does not replace the host glibc ABI. The failure is attributable to that launcher omission, not to an ANN correctness or resource gate. The local native fixture does not establish compatibility with the cluster host's glibc.

The failed output is retained at `$ROOT/a10-20261202/fpg-timing-26327337.pbs-m1.metacentrum.cz/`; its `SHA256SUMS` verifies the sole file `initdb.log`, which is empty. It is not a valid data archive. The PBS stdout/stderr in the unchanged stage contain the successful input checks and the loader diagnostics. The failed stage is `$ROOT/a10-20261202/pg-fpg-timing-60c6545/`. No evidence was overwritten.

## Prepared correction, not submitted

`task43_filter_timing.pbs` now requires a checksummed `ubuntu-26.04.sif` and enters it through `singularity exec --cleanenv` before calling PostgreSQL. It explicitly binds research storage and the job's node-local scratch and passes only required job/path variables. The same script then runs inside that userspace. The prior R3 launcher already uses this container pattern. Shell syntax and `git diff --check` passed; the correction has **not** run as a PBS job and is not yet a demonstrated cluster fix.

Before retry: pin and checksum the existing R3 image, validate PostgreSQL/extension loading and the trainer Python inside it, build a new immutable stage from the corrected pushed commit, and obtain author approval. No knobs, cap, gold definition or coverage gate change. The original stage and failed job remain immutable. No retry or other job was submitted. F-PG remains blocked on cluster-runtime validation; the complete 100K rehearsal remains separately unauthorised.
