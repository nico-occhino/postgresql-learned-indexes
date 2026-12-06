# F-PG source build stop rule — 26333980

**Author action required: build stage stopped after the second failed retry.** No additional build, smoke or timing job has been submitted.

Final build retry `26333980.pbs-m1.metacentrum.cz` exited 2 after 00:00:27 on elmu1-15. It passed all input hashes, entered the pinned container, extracted sources and the private toolchain, and **completed PostgreSQL configure**. Compilation began, but parser generation stopped:

```text
bison: /usr/share/bison/m4sugar/m4sugar.m4: cannot open: No such file or directory
make: submake-generated-headers: Error 2
```

The privately relocated compiler/sysroot worked, but Bison retained its compiled-in `/usr/share/bison` data directory. The private package data are actually under the toolchain's `usr/share/bison`. This is a build-tool relocation defect; no PostgreSQL runtime or library hash was produced, no server started and no measured query ran. It is not a native index consistency failure.

The exact retained evidence is `$ROOT/a10-20261202/fpg-build-26333980.pbs-m1.metacentrum.cz/`:

| File | SHA-256 |
| --- | --- |
| `build-environment.txt` | `c03cf1af09702be42fb0149a7b7c8c82e206f4ff1c43d5349cb06140a2df572d` |
| `configure.log` | `96cdd2e241e21698cedaf1411fb0cd79a55ce5eb980ecf441568141dcb53ee40` |
| `postgresql-build.log` | `34f5a5c6740be4cbc90c0d06fa7e9d6067a078752d229e1ecb6e888995399886` |

The successful runtime-artifact `SHA256SUMS` was never produced; these failure-log hashes are independently recorded here instead of implying a complete build archive.

## Proposed correction, diagnosed but not run as a build

The recipe now explicitly exports `BISON_PKGDATADIR` to the private toolchain's `usr/share/bison` and `M4` to its `usr/bin/m4`. `check_fpg_bison.sh` generated C from one tiny grammar inside the same pinned container with those variables: **PASS**. This only validates the specific missing-data-path correction; it does not establish a successful full PostgreSQL build or extension compilation. Shell syntax also passed.

The build-stage attempts remain: original 26333966 (container mount alias), retry 1 26333975 (missing external lbzip2), retry 2 26333980 (Bison data directory). Timing 26327337 is a separate failed stage with no timing rerun yet. All immutable stages and logs are preserved. The frontend extraction quota failure and rejected qsub with no job ID are recorded separately.

To reopen the build stage, the author must explicitly authorise one additional build attempt with this diagnosed correction. Request stays 8 CPUs, 96 GB, 40 GB scratch, 1 h; source, container, algorithms and scientific gates are unchanged. Stage preparation and submission remain blocked until that exception. Smoke/timing cannot proceed without a verified cluster runtime. This threatens the 11 December driver-on-cluster checkpoint and 15 December primary start; there is no measured runtime projection yet.
