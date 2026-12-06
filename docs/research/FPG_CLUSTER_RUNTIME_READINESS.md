# F-PG cluster runtime preparation

Status: **build inputs incomplete; no cluster runtime built; smoke/timing stages not sealed**. No new job or push was made in this checkpoint. The failed WSL-runtime stage must not be resubmitted.

## Container pin and observed constraints

The R3 image is `$ROOT/postgresql-native-temporal-dli-20261121/stage-r3-constant-cee9ea3.WwUYSMeq/ubuntu-26.04.sif`, independently checked SHA-256 `98676ee2f06dc4ff7a1ad67f1ce23e9520e4c324db5d4610a64dea1d16aaee85`. A read-only frontend invocation succeeded and reported `glibc 2.43`. The image contains Perl but no GCC, make, Bison, Flex, pkg-config, PostgreSQL or pg_config on PATH. The earlier R3 harness extracted a separately supplied PostgreSQL runtime and ran it inside this image; PostgreSQL was not supplied by the image itself.

A read-only fakeroot availability probe failed: the site disallows the necessary user namespace (`unprivileged_userns_clone`), after a squashfuse `allow_other` warning and sandbox-extraction fallback. Therefore an in-container `apt install` under fakeroot is not an available provisioning route on this frontend. Host GCC is Debian 14.2.0; it has not been used to build the runtime and is not accepted as a substitute for the requested container build.

## Prepared source-only recipe

`native/dli/experiments/fpg_cluster_build.sh` is a draft recipe to run inside the pinned container on a build allocation. Its sealed inputs must include PostgreSQL 18.6 source, clean pinned pgvector source, a combined native source overlay and an extracted, pinned unprivileged compiler toolchain/sysroot. It builds PostgreSQL and all three extension libraries, records every binary/library checksum and `objdump` GLIBC symbol requirement, and creates a new runtime archive. The toolchain archive and source hashes are still missing; the recipe has only passed shell syntax, not compilation. No new .so hashes or glibc requirements can truthfully be reported yet. Build flags disable optional ICU/readline/zlib; those choices require disclosure in the final build manifest and do not yet constitute a frozen runtime.

The native pins remain pgvector `f37c13f68b57d2c3472b2214fbcff699d6d34876`, DLI-best overlay `75b23188974eaefe802a39299c4cc818401bc654`, and counter sources specified by `TASK43_COMBINED_BUILD_2026-12-06.json`. The source overlay must be assembled from those distinct revisions, not by using this branch's different native AM tree. No executable or library from WSL may be included in the replacement cluster stage.

## Two requested stages

1. **Smoke — draft only:** `native/dli/experiments/fpg_cluster_smoke.pbs`, one node, 8 CPUs, 96 GB, 20 GB scratch, 15 minutes. It verifies staged hashes, enters the pinned container, verifies the cluster-built runtime hashes, starts a socket-only PostgreSQL cluster, creates vector/lmi/dli, queries the counter GUCs and runs the three-batch, four-arm synthetic validation fixture and independent completeness audit. The trap stops PostgreSQL before hashing logs. Its runtime and source pins cannot be sealed until the build completes. It has not been submitted.
2. **Timing rerun — not sealed:** retains the exact 26327337 timing design and resources (8 CPUs, 96 GB, 100 GB scratch, 4 h). It must follow a passing smoke, name that smoke's runtime/image hashes, and be recorded as the rerun of 26327337. The existing timing wrapper still uses the old Debian-extracted layout; it must be adapted to the newly built prefix layout before review. No retry is ready or authorised by this note.

Shell syntax passed for both new draft scripts and `git diff --check` passed. The next concrete prerequisite is a pinned toolchain/sysroot provisioned without fakeroot, or an author-approved compiler-equipped derivative of the pinned image. Then perform the source build on a short allocation, obtain hashes, and present sealed smoke and timing stages for separate submission approval. No filtered rows or primary data were read.
