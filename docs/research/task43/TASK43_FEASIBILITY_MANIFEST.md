# Task 4.3 feasibility manifest

## Two-node network preflight — 4 December 2026

Purpose: infrastructure-only check of bidirectional TCP reachability on port 25432 between two PBS nodes. This is **not** the PostgreSQL 100K distributed gate and does not test a PostgreSQL handshake, query, scoring or correctness.

- Pushed source revision: `8f9b8c4b547fe6679cccea38a56803535929e5cc`.
- Stage: `postgresql-native-temporal-dli-20261121/task43-net-preflight.WFogQmda`; stage files are covered by `DEPLOYMENT.SHA256`.
- Job: `26276878.pbs-m1.metacentrum.cz`; queued in q_2h at submission. Request: two nodes, 1 CPU and 4 GiB per node, 1 GiB node-local scratch per node, ten minutes; total 2 CPUs and 8 GiB.
- First submission attempt specified q_4h directly and was rejected before a job ID because the queue is route-only (and has a greater minimum walltime). The single retry used the scheduler default routing queue. No previous job was canceled or altered.
- Outcome: PBS exit 0, walltime 00:00:17, artifact checksums passed; local-side output reports bidirectional TCP exchange on port 25432. However the peer-side telemetry file is empty, so the two-sided telemetry requirement is **incomplete**, not a full preflight pass. Archive manifest SHA-256 `5602ca67056532b5e08cced0270f9dbe025bedaa22d25a3013411d7eaa6fcc5d`.


## Peer-output capture retry

The first run's empty peer file prompted a documented harness change: the peer process redirects to the shared archive on the allocated worker instead of relying on PBS stdout routing. This explanation is a hypothesis pending the retry. Commit `2a5ec36`; stage `postgresql-native-temporal-dli-20261121/task43-net-retry.pq7Kndh2`; job `26276939.pbs-m1.metacentrum.cz`. Same 2-CPU, 8-GiB, ten-minute request. **Failed**, exit 1, walltime 00:00:47; the checksum-verified failure archive has manifest SHA-256 `ea5ed47a68c8280236967ab2253314d0d862d2306be973984b9dadd57592f362`. The worker invocation used `pbsdsh -n 1 bash -c ...`; PBS interpreted `-c` as a launcher option and printed usage. The local side then could not complete its peer exchange. Commit `54995a4` adds the required `--` separator and passed shell syntax and four portable tests, but has **not** been run under PBS. Stop this preflight after the incomplete run and failed retry; no further job was submitted. No PostgreSQL server or primary benchmark is involved.

## Author-authorized corrected retry

After the first run's incomplete peer telemetry and the failed retry, the author authorized one more small network preflight. Job `26277091.pbs-m1.metacentrum.cz` was staged from pushed commit `13aadb98d8d7ef65707f16b19c519199b8da53f8` under `postgresql-native-temporal-dli-20261121/task43-net-author-retry.ozN2dNF8`. The stage's deployment checksums, shell syntax and four portable preflight tests passed before submission. The request is two nodes, 1 CPU and 4 GiB per node, 1 GiB node-local scratch per node and ten minutes. **Outcome: PASS for this network-only preflight.** PBS finalized with exit 0 and walltime 00:00:13; reported whole-job memory was 30,516 KiB. Both local and peer JSON records report successful bidirectional TCP exchange on port 25432, and all archived checksums passed. Archive manifest SHA-256 `a2df9cbc5829719c38f57a1b28b6e96aede7d0a2512cd276c40a94ac67180f63`. Network interface byte deltas include other node traffic and are not a throughput measurement. This remains an infrastructure probe, not the PostgreSQL 100K distributed gate.

## Worker-launch bootstrap preflight — 4 December 2026

**Submitted, not yet validated.** Job 26281341.pbs-m1.metacentrum.cz requests two nodes with one CPU and 4 GiB each for at most ten minutes. Source commit 8df2882; immutable input stage directory task43-bootstrap-8df2882-7dUS5k contains the source archive and inputs.sha256. It tests one validated nodefile leader rank per host, sparse task environments and fresh per-host logs through pbsdsh. The target command is hostname only. This is not a PostgreSQL startup test, a performance measurement, or the 100K two-node gate. Its PBS exit, both worker logs and output checksums must all pass before this preflight is accepted.

### First launcher preflight failed: scheduler placement

Job 26281341 exited 1 after two seconds. Its staged inputs passed SHA-256 checks, but no worker was launched: the nodefile allocation guard rejected the request because PBS placed both chunks on the same host, as confirmed by exec_host elmo2-3/10+elmo2-3/13. The job requested two chunks without place=scatter, which does not guarantee distinct hosts. No PostgreSQL or research data was touched. This is a placement failure, not a passing multi-node test. One corrected infrastructure retry will explicitly request place=scatter and retain the same guard, source and resource limits; the retry outcome will be recorded separately.

### Scatter-placement retry

Submitted job 26281356.pbs-m1.metacentrum.cz from unchanged source commit 8df2882, stage task43-bootstrap-scatter-8df2882-jqfB0C. It requests place=scatter, two one-CPU/four-GiB chunks and ten minutes. Outcome and log/hash checks are pending. It is the one documented infrastructure retry; a further failure stops this preflight for review.

**Retry outcome: PASS for worker-launch infrastructure only.** Job 26281356 exited 0 after 00:00:12; PBS placed it on distinct hosts elmo2-3 and elmo4-1. The gate reports successful ranks 0 and 1, each with a fresh worker log and exit 0. Independent sha256sum verification passed for every staged source and both logs plus the gate JSON. The input-manifest SHA-256 is bc8c55898b549b89ddbd3ac66aeb1df51238c22d074805bbf1014f4a5875a575; the output-manifest SHA-256 is 96584f0e68aac038332ce4da8ae35c941a5b43313d2f833280ac639acf916e92. This does not establish PostgreSQL startup, cross-node query correctness or the 100K gate.

## F-PG timing failure and planned rerun

Job `26327337.pbs-m1.metacentrum.cz` **FAILED**, exit 1, elapsed 00:00:02. Source `60c6545441c53f201b38157f89ad7b48c33f4a2f`, stage `$ROOT/a10-20261202/pg-fpg-timing-60c6545/`, input-manifest SHA-256 `46d95d271499136547eba8c5d70d565472be74bf0d6889d2ba0324d516c82894`. All inputs and extension hashes passed; copied WSL PostgreSQL then required GLIBC_2.43 unavailable on the compute host, before initdb completed. No measurements were collected. Failure accepted by the author against `ceaaefb`. Any next timing attempt is a **recorded rerun of 26327337**, not a new successful first attempt. No rerun ID exists. Runtime source-build and smoke preparation are tracked in `fpg/FPG_CLUSTER_RUNTIME_READINESS.md`; no new jobs have been submitted.

## Cluster-native runtime build — first attempt

Job `26333966.pbs-m1.metacentrum.cz`, verified queued in q_2h: 8 CPUs, 96 GB, 40 GB scratch, 1 h. Source recipe `fefa47f0937dac0269f99855470de6080d6c9975`; stage `$ROOT/a10-20261202/fpg-cluster-build-fefa47f/`; input-manifest SHA-256 `5e61ff2696209a967a8f9c7885f85431a2d52b63363b4757c847d88d5bc50778`. All ten input hashes passed on the submission host. Purpose: build PostgreSQL 18.6 and the pinned combined native extensions inside the R3 image on compute-node scratch; record binary hashes and GLIBC symbol requirements. Outcome pending. This is build attempt 0; the separate timing attempt 26327337 remains failed, and its future retry counter is not reset. No smoke or timing rerun has been submitted.

### Build 26333966 failed before compilation; first retry prepared

Final PBS exit 255, walltime 00:00:03, elmu1-12. All ten stage checksums passed, then Singularity rejected the shared-storage destination bind with `path escapes from parent`. No PostgreSQL compilation or primary data occurred. The stage and stdout/stderr are preserved. The fix changes only mount destinations to `/inputs`, `/work`, `/outputs` and `/research`; source components and build flags remain unchanged. A frontend read-only launch with the corrected input/research mounts succeeded and reported Python 3.12.15 inside the pinned container. Shell syntax and diff checks passed. The next build is **retry 1 of at most 2** for this build stage, under standing authorisation; timing 26327337 remains a separate failed stage with no retry yet submitted.

### Build retry 1 submitted

`26333975.pbs-m1.metacentrum.cz`, queued in q_2h, 8 CPUs / 96 GB / 40 GB scratch / 1 h. Pushed fix `b8f2a5211030b463333062f6967997239e189bdc`; stage `$ROOT/a10-20261202/fpg-cluster-build-retry1-b8f2a52/`; input-manifest SHA-256 `7c58c1dec3558237ddf89c861fea43bdd7965eacbe1caac35de7486f4d0b63b6`. All ten checksums passed before submission from that stage. This is the first recorded retry of build 26333966; original inputs/evidence remain unchanged. Outcome pending.

### Build retry 1 failed before compilation; final retry preparation

26333975 exited 2 after 00:00:07. Flat mounts succeeded and both host/inside-stage checksums passed, but the minimal image's tar attempted unavailable `lbzip2` on the PostgreSQL .tar.bz2. No compilation or data ran. Corrected source extraction uses the pinned Python tarfile/bz2 module and safe data filter, preserving the original official source bytes. A configure-only frontend preflight successfully reached Python extraction but failed writing its private temporary tree with `Disk quota exceeded`; it did **not** pass configure. This is retained as a distinct failed preflight, not hidden. The full build uses allocated node-local scratch, not frontend /tmp. One final build retry (retry 2 of 2) is permitted under the standing rule; any failure of that retry stops the build stage for the author. Timing and smoke have not been retried/submitted.

### Build retry 2 submitted; final permitted retry

`26333980.pbs-m1.metacentrum.cz`, queued in q_2h, 8 CPUs / 96 GB / 40 GB scratch / 1 h. Pushed source `968bb87b7510c72ca4d8a6a1b59350e6f82deca8`; stage `$ROOT/a10-20261202/fpg-cluster-build-retry2-968bb87/`; input-manifest SHA-256 `cf760bd85d8d12f3802e140f2476eb0dd80ee169e886668246fe5257171be3d8`. All ten hashes passed. One initial qsub call failed closing its temporary script with `Disk quota exceeded`, before a job ID; the failed frontend preflight extraction tree was removed after preserving the failure record, while every authoritative source/stage/job artifact remains. The unchanged stage then submitted successfully. Outcome pending. A failure of this second retry triggers the standing stop rule.

### Build retry 2 FAILED — stop rule applied

26333980 exited 2 after 00:00:27. Input/container/extraction/configure passed; compilation failed at Bison's relocated data path. Evidence/hashes and targeted diagnostic are in `fpg/FPG_BUILD_STOP_26333980.md`. BISON_PKGDATADIR/M4 correction passes one tiny grammar generation inside the pinned container, not a full build. The build stage is STOPPED after retry 2 of 2; no further build, smoke or timing job submitted. Author approval is required for an additional build attempt.

### Author-authorised additional build after stop rule

After reviewing the second failed retry and targeted Bison diagnostic, the author explicitly approved **one additional build attempt**. Submitted `26333986.pbs-m1.metacentrum.cz`, verified queued, 8 CPUs / 96 GB / 40 GB scratch / 1 h. Pushed fix `b9da471f24974c9bb96e89010fa5051eaec0368d`; stage `$ROOT/a10-20261202/fpg-cluster-build-author-extra-b9da471/`; input-manifest SHA-256 `2ca6dceece925f1683832115fcd783dac182296890398ea452bb1f8151cac53b`. All ten hashes passed before submission from the stage directory. Outcome pending. This is a one-job author exception, not a reset of retries; another failure stops again. Prior build/timing failures remain part of the record.

### Author-extra build 26333986 FAILED — exception exhausted

Exit 2, 00:00:25, elmu1-1. Configure and Bison succeeded; relocated Perl could not locate File::Compare.pm / FindBin.pm during PostgreSQL catalog/node header generation. Log: `$ROOT/a10-20261202/fpg-build-26333986.pbs-m1.metacentrum.cz/postgresql-build.log`; stage/stdout/stderr preserved. No finished runtime, smoke, timing retry or primary rows. The author-authorised single additional build is exhausted and the stage is stopped again; no further submission made. Independent memory/distributed engineering now proceeds under the author's new request and includes CLI/C-CLI, with no compute job submitted.

### Author approval to reopen build for Perl relocation correction

After the failed extra build 26333986, the author explicitly approved **one more runtime build** with the Perl-path correction. The private File::Compare and FindBin files exist. A targeted in-container preflight with PERL5LIB pointing to the private core/architecture module directories passed imports of File::Compare, FindBin, File::Find, Getopt::Long, IPC::Open3, Time::HiRes and List::Util (including XS modules). The build recipe now sets those paths and executes these imports plus a Bison-data readability check before configure. This is a tool preflight, not a full build pass. No retry allowance is reset; the approved additional attempt will be recorded separately and any failure stops again.

### Perl-path corrected build submitted under separate author approval

`26334147.pbs-m1.metacentrum.cz`, verified queued, 8 CPUs / 96 GB / 40 GB scratch / 1 h. Source `1f70a0d886498bedea032315d1d43cc3f7099c34`; stage `$ROOT/a10-20261202/fpg-cluster-build-author-perl-1f70a0d/`; input-manifest SHA-256 `601ed0c822d13c2b0fe4522b370660c1f7a6bd2e89b8213e994c6e4568c9b96d`. All ten hashes passed. This is the single additional build explicitly approved after 26333986; prior failures are not reset or removed. Outcome pending. A failure stops further build submissions again.

## Interactive session 1 and manually validated batch build

Author approved up to three interactive sessions. Session 26336124, 8 CPUs/96 GB/100 GB scratch/4 h, exit 0 after 12m44s. Manual runtime and native gates passed; exact receipt and archive hashes are in `fpg/FPG_INTERACTIVE_RUNTIME_26336124.md`. Intermediate failures were debugged in the same session and retained. Session does not count as a batch retry.

After manual pass, submitted batch build 26336463 from source fb0db9ac9fdb05e249953897623414184f9cbed3, stage `$ROOT/a10-20261202/fpg-verified-build-fb0db9a/`, input-manifest SHA-256 d5015c76c947295be9dcd82e87bebaa372fabe7c0848a54036a85b0e16e5cbab. All 11 hashes passed. Request 8 CPUs/96 GB/40 GB scratch/1 h; outcome pending. The author allows two batch retries after this interactive validation; this permission is recorded separately from all earlier failed build attempts.

### Verified batch build PASS and smoke submitted

26336463: exit 0, walltime 00:01:03. Artifact checksums and 75-file runtime receipt passed independent admission. Exact hashes, image and limits are in `fpg/FPG_CLUSTER_RUNTIME_26336463.md`. This is the runtime chosen for subsequent jobs, not the manual debug archive.

Smoke job 26336500 submitted from `$ROOT/a10-20261202/fpg-cluster-smoke-d91aaaa/`, source d91aaaa (pushed), input-manifest SHA-256 a411e3b7edef1ab3d8078a50da9354308c347a1537bc71b62ebe5f749df90832. Seven input hashes passed; request 8 CPUs/96 GB/20 GB scratch/15 min. First smoke attempt for this admitted runtime; outcome pending.

### Smoke 26336500 PASS

Exit 0, 00:00:53. All archived SHA256SUMS passed; native four-arm exact/count checks, CLI/C-CLI publications, 96-request/48-coverage stream and shutdown-before-hash gates passed. Admission JSON SHA-256 `62b7da97bddf9ca438365606b9c0d847cd0b43e4995929deeb3bba5c2a1d16fd`; archive-manifest SHA-256 `a1a3cccdca84182e9ec6ae30de9baffbf07590bfaae51702e2428de6c1ab4bab`. The admitted runtime is the output of batch build 26336463; no smoke retry was needed. Timing rerun preparation follows under standing authorisation.

### 6 December: admitted-runtime timing rerun submitted

## Timing rerun 26336570 submitted — validation only

**Submitted:** 26336570, 8 CPUs / 96 GB / 100 GB scratch / 4 h, from sealed stage `$ROOT/a10-20261202/fpg-timing-rerun-26327337-e0a8896/`. Source e0a8896a02cfa5522b733b054ebf986d894e922a is pushed. All 11 input hashes passed; input-manifest SHA-256 `f59288539e624ffb6c2e157bfb5c06d598f42a39b7f3e7a719c289aa532c365f`. This is the documented timing rerun of 26327337 (failed before PostgreSQL startup because a WSL runtime required an incompatible host glibc). The new run uses admitted batch runtime 26336463 inside the pinned R3 container and smoke admission 26336500. No WSL PostgreSQL binaries are used.

**Scope:** the unchanged two-batch, one-validation-query-per-set timing design; four filtering arms, no test rows and no primary inference. CLI and C-CLI have passed native publication smoke and remain included in memory/distributed preparation. Their stream integration is still required before expanded experiments. Outcome pending; no author action needed. Next: verify timing gates and measured cost, finish independent rehearsal admission, then the 100K validation rehearsal and author F-PG freeze package. No primary submission before freeze.

### Timing rerun 26336570 FAILED — coverage stop applied

## ACTION: F-PG stopped on HNSW coverage — author decision needed

**Failed:** timing rerun 26336570, exit 1 after 00:01:36. Runtime startup succeeded. W1 batch 0 val_cor_0.01, query 0: HNSW strict_order at ef_search=1000 returned 9,939 of cap 10,000 and omitted oracle IDs 5238, 8178, 9686. Named control_idx scan confirmed. All 14 archive hashes passed; shutdown preceded hashing. No timing projection, rehearsal or primary acceptance; no retry submitted. See task43/fpg/FPG_TIMING_FAILURE_26336570.md and its derived JSON (SHA-256 ae64fbc5915d41f2b96a078c10f0ce81d72e49772a7aa6917b5dece7eb1d3364).

**Decision needed:** preserve the stop, or authorize a diagnostic/policy amendment. strict_order can suppress later-discovered closer candidates, but the log cannot isolate the cause of these three omissions. Cap already equals the live population. No setting, threshold or gate changed. Runtime build/smoke remain passed, including CLI/C-CLI. The 15 December F-PG primary target now depends on this decision; no complete measured runtime projection exists. M-PG/D-PG preparation remains independent under existing gates. No PostgreSQL job remains running from this milestone.

### Author-authorized HNSW diagnostic submitted

## HNSW ordering diagnostic 26336710 submitted — F-PG still stopped

Author authorized the strict/relaxed diagnostic after the coverage stop. Submitted one 8-CPU/96-GB/20-GB-scratch/15-minute job from `$ROOT/a10-20261202/hnsw-order-diagnostic-7df2195/`, pushed source 7df2195d006b7258eafca327ed4bde29f5519cf9. Eight input hashes passed; input-manifest SHA-256 `38ce954f47c794134080214cc7ed12ad56d71556b0e5d3db129abb5e6dc29226`. This is a separate diagnostic, not a retry or primary. Outcome pending.

Both scan modes use the same newly built serial HNSW graph and the identical W1 batch-0 validation query, cap and scan limits. Historical graph byte identity is not claimed. Full raw plans/candidates remain on MetaCentrum; only a small derived result returns. Exact SQL gold, shared G1 membership and rerank counts are checked. Local diagnostic tests: 3 passed; PBS shell syntax passed. The approved F-PG strict_order policy and failed coverage result remain unchanged; no rehearsal or primary submitted.

### 26336710 failed; validation-wide diagnostic authorized

## Validation-wide HNSW diagnostic — 6 December 2026

26336710 failed before graph construction: the diagnostic passed the full
corpus to the loader with payload arrays defined for the 100K plan prefix.
All seven archive hashes passed; this was a diagnostic bookkeeping defect,
not evidence about strict or relaxed ordering. No comparison exists from it.
The regression now demonstrates the old shape error and the plan-prefix fix.

The author requests broader evidence before any decision. The new diagnostic
includes **all 21 snapshots and all 64 validation queries per set**, for W1's
six independent and two correlated sets and W2's five independent sets.
The W2 0.003 cell remains excluded under A10.7a. This is 34,944 mode/query
observations on the shared 100K smoke plans; no test rows are used. Both modes
use the same graph at each snapshot and the original insert/delete lifecycle,
with no extra rebuild or VACUUM. The cap, ef_search=1000 and scan limits stay
fixed. HNSW is built serially; byte identity with the failed historical graph
is not claimed.

A separate diagnostic-only runtime adds scan-local returned/skipped counters,
tuple-limit/memory-limit flags and exhausted-frontier evidence at existing
branches. It does not change traversal or emission decisions. A cap stop is
reported when the executor receives L rows; otherwise native flags distinguish
limit and exhaustion. Limits and exhaustion are not inferred from short row
counts. Per-mode flags are retained even when the final outcome is cap.
The runtime is rebuilt inside the pinned R3 container and must pass the native
four-arm gate before this diagnostic. Production binaries/stages are untouched;
this instrumented runtime is **not** authorized for performance measurement.

The bounded request is 8 CPUs / 96 GB / 40 GB scratch / 4 h, including build.
It is a diagnostic resource ceiling, not a primary walltime projection. Any
incomplete run remains incomplete; no setting is selected from partial data.
Per-query work, coverage, missing IDs and native stop evidence remain on
MetaCentrum; only small aggregate evidence comes back.

After complete validation, prepare a dated amendment for author approval:
(a) relaxed_order with mandatory exact rerank and the unchanged coverage gate;
or (b), if both modes still fail correlated coverage, retain the independent
hard gate and describe correlated failures separately as exploratory. Neither
option is implemented by this note. No F-PG rehearsal or test-row use proceeds
until the author decides. No cap, grid, threshold or gold definition changes.

### Validation-wide diagnostic submitted

## HNSW validation-wide diagnostic 26336993 submitted — no policy decision yet

**Submitted:** one 8-CPU/96-GB/40-GB-scratch/4-hour diagnostic, source a766dea4a52c09add9308bfd266fb08c24c3d3e7 (pushed), stage `$ROOT/a10-20261202/hnsw-validation-wide-a766dea/`. All 14 stage hashes passed; input-manifest SHA-256 `be859445313f748a574fea5a4d3d7136e9ccabf7ed1b8a7c4ca1fc1be783dd28`. Includes an isolated cluster build with diagnostic-only stop counters and a required native fixture. Outcome pending. Production runtime, failed archives and Qdrant artifacts are untouched.

**Scope:** 21 snapshots × 64 queries × (8 W1 sets + 5 W2 sets) × 2 scan orders = 34,944 observations. Both orders share each snapshot's graph; cap, high-work knob and scan limits are unchanged. W2 0.003 stays excluded. No test rows. 26336710 is retained as a failed diagnostic (prefix-shape bug), not an ordering result. Local focused HNSW checks: 12 passed, 2 skipped; pinned-source instrumentation and shape regression passed, PBS/build shell syntax passed. No rehearsal/primary submitted. After complete evidence, propose a dated amendment for author approval; do not choose from one query or partial output.

## HNSW validation-wide diagnostic 26337577 submitted (rerun of 26336993) — no policy decision yet

**Complete (read 6 December 2026):** 34,944 of 34,944 rows; job SHA256SUMS verified. Coverage failures over all 17,472 validation queries: strict_order 3,514 (20.1%), relaxed_order 394 (2.3%); W1 val_cor_0.1 keeps 262 relaxed failures (cap-stopped; HNSW under a correlated filter). PostgreSQL gold differs from the shared G1 on 440 queries (2.5%). Per-set table: [rehearsal note](../HNSW_DIAGNOSTIC_REHEARSAL_2026-12-06.md#cluster-diagnostic-26337577-evidence-of-record). The decisions below were taken by the author on 6 December 2026 (amendment in the preregistration draft).

**Failed:** 26336993 exited 1 in its build step after one minute: `hnsw_diagnostic_build.sh` ran `hnsw_stop_overlay.py`
as a script (`ModuleNotFoundError: No module named 'native'`). No graph was built and no row read.

**Rehearsed locally before resubmission** (disposable PostgreSQL 18.6 with the staged extensions, pinned 100K smoke
plans, validation panels only): two further defects fixed (scan notices lost because the handler was removed before
`hnswendscan`; the build step) and one finding recorded (PostgreSQL's exact top 30 differs from the shared,
Qdrant-representation G1 on 47 of 2,496 validation queries in snapshots 0–2; the diagnostic now records
`exact_agrees_shared_g1` instead of stopping). Evidence: [rehearsal note](../HNSW_DIAGNOSTIC_REHEARSAL_2026-12-06.md).

**Submitted:** 26337577, source `97102fa0b2d8d360570b7c83e4c7d132f5fb6e85` (pushed), stage
`$ROOT/a10-20261202/hnsw-validation-wide-97102fa/` (unchanged inputs hard-linked from the a766dea stage;
`cli-source.tar` = `git archive <commit> native tests`), input manifest SHA-256 `5f58675e338f0f1904bff21d6149ee9542bff9bf3873b85dc1e3c735253b3590`; 8 CPUs, 96 GB,
walltime 10 h (projected 2.5–3 h). Same scope as 26336993 (34,944 observations). Recorded as its rerun.

**Pending author decisions** (pre-data, validation only): PostgreSQL gold (own exact search vs the shared G1), HNSW
order (relaxed_order recommended), and the HNSW coverage gate (against exact search, as Qdrant's HNSW known answer).

## F-PG timing rerun 26339769 submitted (rerun of 26336570) under the 6 December amendment

**Submitted:** 26339769, source `1d27341fc838812930f37629b8330548a387b494` (pushed; PostgreSQL G1, HNSW
relaxed_order, coverage-gate scope), stage `$ROOT/a10-20261202/fpg-timing-rerun-26336570-1d27341/` (runtime, trainer,
container and admissions hard-linked from the e0a8896 stage; `source.tar` = `git archive <commit> native tests`), input
manifest SHA-256 `0e5fb4e231bf157f1f9174d07305ff7fa17db11c4cbc44f0e46953818c4e198a`; 8 CPUs, 96 GB, 4 h. Projection
segment only (two batches, one validation query per set). The same driver completed locally in 93 s on the pinned
plans (all four arms; recall 1.0 at every highest knob; coverage 26/26).

## F-PG 100K rehearsal submitted, 6 December 2026 (validation panels only)

**Source** `f5fee10f11092d902d31db61553d726bb19a2a25` (pushed); stage `$ROOT/a10-20261202/fpg-rehearsal-f5fee10/`
(runtime, binaries, trainer, image and admissions hard-linked from the timing-rerun stage `fpg-timing-rerun-26336570-1d27341`;
`source.tar` = `git archive f5fee10 native tests`, SHA-256 `63ed1120…`; `inputs.sha256` verified on the frontend).
Approved F-PG amendment and grids; IVFFlat lists 100. Each job has 8 CPUs, 96 GB and a 24 h walltime, and replays its workload's full 100K stream.

**Split:** one validation set per job. The planned 17 multi-set jobs were not submitted, because `qsub -v` and singularity
`--env` both split values on commas, so a comma-separated `SETS` would have lost every set after the first. The author
chose single-set jobs (no code change); the measurements are unaffected. Defect to fix before the 1M primary runs: use a
non-comma separator.

**Jobs (40):** W1 e1 26347802–09, dli_best 26347810–17, hnsw 26347818–25, ivfflat 26347826–33, each over the sets
val_ind_1, 0.3, 0.1, 0.03, 0.01, 0.003, val_cor_0.1, val_cor_0.01 in that order; W2 hnsw 26347834–38 (val_ind_1, 0.3,
0.1, 0.03, 0.01); W2 e1 26347839, dli_best 26347840, ivfflat 26347842 (all W2 sets). Outputs:
`$ROOT/a10-20261202/fpg-rehearsal-<WL>-<ARM>[-<set>]-<jobid>/`.

## D-PG two-node gate 26348226 submitted, 6 December 2026

**Source** `c2cc66e` (pushed); stage `$ROOT/a10-20261202/dpg-gate-c2cc66e/`: `source.tar` = `git archive c2cc66e
native tests` (SHA-256 `bbed33ec…`), the ten top-level D-PG scripts (checked on the frontend to equal their copies in
the archive), and the sealed runtime 26336463, trainer and image hard-linked from the rehearsal stage. Input manifest
SHA-256 `f1202f3e…`; all inputs verified. Frontend dry checks: plan and corpus paths exist, launcher imports under the
host Python 3.13, shell syntax.

**Proposed job:** `qsub -l select=2:ncpus=8:mem=96gb:scratch_ssd=100gb:cpu_vendor=amd -l place=scatter -v
IN=..,OUT_ROOT=$ROOT/a10-20261202,LMI_ROOT=$ROOT,S=2,ARMS=dli_best+hnsw+cli+ccli,MODE=gate task43_dpg.pbs`:
100K W1 validation plan, all 21 batches, 64 validation queries at snapshots 0, 10 and 20; every D-PG gate. The
walltime is set from the local two-shard timing. The deadline for this gate to pass is 20 December 2026.

**Submitted (author authorised, 6 December 2026):** 26348226.pbs-m1.metacentrum.cz, walltime 6 h. Local two-shard
timing at full length (all 21 batches, 4 queries at snapshots 0/10/20, full grids): DLI-best 48 s, HNSW 237 s, CLI
167 s, C-CLI 125 s, every gate passed. Scaled to 64 queries, that is about 52 min; with the 1.5× rule and 2× for
cluster and network, about 2.6 h, so 6 h is requested.

## F-PG CLI rehearsal, correlated reruns and M-PG cgroup probe submitted, 6 December 2026

**Source** `de3117d` (pushed). Stage `$ROOT/a10-20261202/fpg-rehearsal-de3117d/` (`source.tar` SHA-256 `c2f669c5…`;
runtime, trainer, image and admissions hard-linked from `fpg-rehearsal-f5fee10`), all inputs verified. Author
authorised.

- **CLI / C-CLI rehearsal (10 jobs, 8 CPUs, 96 GB, 24 h):** CLI 26348570–73 (W1: val_ind_1+0.3, val_ind_0.1+0.03,
  val_ind_0.01+0.003, val_cor_0.1+0.01), 26348574 (W2, all sets); C-CLI 26348575–79 in the same order. Proposed
  grid = the DLI candidate grid; coverage gated on the independent sets.
- **Reruns under the correlated-gate amendment:** 26348580 (W1 E1 val_cor_0.1, rerun of 26347808), 26348581
  (W1 DLI-best val_cor_0.1, rerun of 26347816). Further correlated stops from the f5fee10 jobs, if any, are rerun the
  same way and recorded here.
- **M-PG cgroup probe:** 26348582, stage `$ROOT/a10-20261202/mpg-cgroup-probe-de3117d/`, 1 CPU, 2 GB, 15 min.

## F-PG rehearsal complete; D-PG two-node gate PASSED — 7 December 2026

**D-PG gate 26348226: PASS** (rc 0, 37 min; alfrid4 EPYC 9554 + turin21 EPYC 7543; SHA256SUMS verified; both
servers stopped before hashing; secret removed). Every arm passed every gate: DLI-best, CLI and C-CLI each 192 merged
and 384 per-shard exhaustive known answers, 42 membership checks and 3,456 accounted requests; HNSW 2,112 accounted
requests (coverage measured, not gated). The 20 December D-PG gate is met.

**F-PG rehearsal:** 46 jobs complete, all checksums verified; every exhaustive arm passed coverage on every independent
set. E1, DLI-best, CLI and C-CLI bracket 0.90 everywhere on the independent sets; HNSW never brackets and IVFFlat does
not at small s, because the fixed cap with iterative scans fills L whatever the knob. Author amendment required before
any test row. Correlated reruns 26364099–101 submitted (authorised). Details and the 1M cost projection:
[verdict](fpg/FPG_REHEARSAL_VERDICT_2026-12-07.md).

## F-PG 1M timing submitted, 7 December 2026 (validation only; before the freeze)

Author authorised. Source `72b1224` (pushed); stage `$ROOT/a10-20261202/fpg-timing1m-72b1224/` (`source.tar`
SHA-256 `2bc0989d…`; runtime 26336463, trainer, image and admissions hard-linked; all inputs verified; config check on
the frontend: `timing_1m` true, window 0–20, plan path exists). Jobs (8 CPUs, 96 GB, 24 h): E1 26364573, DLI-best
26364574, HNSW 26364575, IVFFlat 26364576, CLI 26364577, C-CLI 26364578 — W1 1M plan, the 64 validation queries of
the unfiltered `val` set as s = 1 at every batch, primary execution rules. **Not primary data:** the job script is
`task43_filter_primary.pbs`, so the output directories are named `fpg-primary-W1-<arm>-val-b0-20-<job>`; `val` in the
name and `timing_1m` in `config.json` identify them as the timing run. Purpose: per-batch maintenance at 1M and time
per scored vector, to size the primary's 24 h windows before the freeze.

## M-PG base builds submitted, 7 December 2026 (100K smoke plan, validation, full memory)

Author authorised. Source `5b8dd22` (pushed); stage `$ROOT/a10-20261202/mpg-5b8dd22/` (`source.tar` SHA-256
`b3ecb94a…`; runtime 26336463, trainer, image and admissions hard-linked; all inputs verified; the twelve D-PG/M-PG
scripts equal their copies in the archive; config check on the frontend: mode mpg-base, set val, batch 20, plan
exists). One node, 8 CPUs, 96 GB, 4 h each: E1 26364623, DLI-best 26364624, IVFFlat 26364625, HNSW 26364626,
CLI 26364627, C-CLI 26364628 (`task43_dpg.pbs MODE=mpg-base S=1`). Next: each arm's knob from its build rows, then
the six full-memory evaluations (`task43_mpg_eval.pbs`, authorised), from which B is read.

## M-PG base results, IVFFlat rerun and full-memory evaluations, 7 December 2026

Base builds 26364623–28: E1, DLI-best, HNSW, CLI, C-CLI passed (F and snapshots in
`task43/TASK43_MEMORY_DISTRIBUTED_CLI_ENGINEERING.md`); IVFFlat 26364625 stopped on the exhaustive G1 gate (cause: the
operator class ranks by the negative inner product of normalised float16 vectors). Author decision: IVFFlat gated in
its own measure. **Rerun:** 26365951 (IVFFlat, rerun of 26364625), stage `$ROOT/a10-20261202/mpg-1a143cb/` (source
`1a143cb`, pushed; inputs verified). **Knobs** (batch 20, validation, C1 integer rule): E1 20,000 (0.9073), DLI-best
7,000 (0.9036), HNSW 30 (0.9380, first grid point), CLI 10,000 (0.9271), C-CLI 5,000 (0.9234). **Full-memory
evaluations** (authorised; 8 CPUs, 96 GB, 4 h; `task43_mpg_eval.pbs` from `mpg-1a143cb`): E1 26365956, DLI-best
26365957, HNSW 26365958, CLI 26365959, C-CLI 26365960. IVFFlat's evaluation follows its rebuild. B is read from these.

## M-PG full-memory evaluations resubmitted, 7 December 2026

26365956–60 failed at start-up (no measurement): the evaluation job did not bind the research storage at `/research`;
fixed in `df99d30` / `7b8c617` (pushed). Author authorised the resubmission. Stage `$ROOT/a10-20261202/mpg-eval-7b8c617/`
(inputs verified, the staged job binds `/research`, shell syntax checked). Jobs (8 CPUs, 96 GB, 4 h): E1 26367089
(knob 20,000; rerun of 26365956), DLI-best 26367090 (7,000; rerun of 26365957), HNSW 26367091 (30; rerun of
26365958), CLI 26367092 (10,000; rerun of 26365959), C-CLI 26367093 (5,000; rerun of 26365960), IVFFlat 26367094
(probes 8, recall 0.9526 at batch 20 of rebuild 26365951; first evaluation). B is read from these six.

## M-PG cgroup recovery canary, 7 December 2026

## M-PG recovery: E1 canary 26374185 submitted — other failed arms held

Codex reconciled Claude's clean checkout and GitHub at 88d5e58, then isolated this repair on `fix/mpg-eval-recovery-20261207`. The active research branch, watcher and existing jobs remain untouched. Five archives (26367089/91/92/93/94) passed checksums; every failure was the same in-container missing-memory-cgroup exception after server startup, before measurement. Details: task43/mpg/MPG_EVAL_RECOVERY_2026-12-07.md.

Corrected E1 rerun 26374185 submitted from pushed b52f515ff0e427eaa9cdf9f22f797795b558f38b; stage `$ROOT/a10-20261202/mpg-eval-recovery-b52f515/`, input-manifest SHA-256 `8d7129140166c7868652a4f1ec7fc621d7bb5e153e7886dcb5f9c90362cebfcf`. Thirteen stage hashes passed. Same E1 snapshot/knob 20000; 8 CPUs, 96 GB, 100 GB scratch, 4 h. This is a documented rerun of 26367089, not a changed treatment. Outcome pending. Host cgroup resolution/read-only bind is checked by identity and exact memory/swap limits before startup. Native binaries remain unchanged.

129 Task 4.3 tests passed, 9 skipped; real-image synthetic binding fixture passed. The other four failed arms await the E1 canary's binding, sampling, archive and three-pass query-consistency gates. DLI-best 26367090 remains queued and is not duplicated. No B value, memory caps or results released; no author action needed for the authorized recovery.

## M-PG recovery canary admitted and remaining reruns submitted

## M-PG repair validated; five failed evaluations resubmitted

**E1 canary 26374185 PASS:** exit 0, 00:01:18. Independent admission checked 12/12 archive files, the host/container accounting proof, 96-GiB limit, nonzero memory samples, server shutdown and all 192 query-pass results (zero inconsistent). Receipt: MPG_EVAL_ADMISSION_26374185.json; SHA256SUMS SHA-256 `fc912696f6847ec058476450f69219c0119eb8cc87ffd98e54d8eb13fd48fa37`. This is engineering admission, not released memory-performance evidence.

**Remaining recorded reruns submitted after that admission:** HNSW 26374328 (rerun of 26367091, knob 30), CLI 26374329 (26367092, 10000), C-CLI 26374330 (26367093, 5000), IVFFlat 26374331 (26367094, 8). Same pushed repair source b52f515 and sealed stage `$ROOT/a10-20261202/mpg-eval-recovery-b52f515/`; all 13 input hashes checked for each submission. Resources unchanged: 8 CPUs, 96 GB, 100 GB scratch, 4 h each. Their outcomes are pending. Full mapping and stage hash: MPG_EVAL_RECOVERY_JOBS_2026-12-07.json.

**Coordination:** repair branch `fix/mpg-eval-recovery-20261207` is pushed separately; Claude's active research checkout remains at 88d5e58 and is not modified. Do not duplicate these reruns. Original DLI-best 26367090 was queued and is left untouched; no DLI-best replacement submitted. Existing timing and Qdrant jobs/stages are untouched. Once all required full-memory evaluations pass, B/caps still need their existing verification/freeze process. No new capped jobs or performance claims in this recovery.

## Five admissions and approved DLI-best replacement

## Five M-PG evaluations admitted; DLI-best replacement 26374549 pending

**Completed and independently admitted:** E1 26374185 (1m18s), HNSW 26374328 (47s), CLI 26374329 (1m14s), C-CLI 26374330 (1m19s), IVFFlat 26374331 (1m26s), all exit 0. Each archive passed 12 file hashes, verified host/container memory accounting at 103079215104 bytes, nonzero sampling, clean shutdown and all three 64-query passes with zero inconsistent results: 960/960 total. This is engineering admission, not a released memory-performance comparison.

**Author-approved cancellation/replacement:** original DLI-best 26367090 was rechecked as Q, then cancelled because its known-bad script would repeat the missing-cgroup failure. It is superseded, not reported as a measured failure. Replacement 26374549 uses the same snapshot and knob 7000, 8 CPUs/96 GB/100 GB scratch/4 h, from `$ROOT/a10-20261202/mpg-eval-dli-best-replacement-b52f515/`; all 13 input hashes passed, input-manifest SHA-256 `13a1f1fffbb7460c4711ca2fc6e7ef1c766e3ed39b09959b19364f05d2b3f623`, source b52f515ff0e427eaa9cdf9f22f797795b558f38b. Outcome pending. No other original job or Qdrant artifact changed.

Combined small receipt: MPG_FULL_MEMORY_ADMISSIONS_PARTIAL_2026-12-07.json, SHA-256 `68ba3fd44c0d376dfab96b49cea1231379b7951813f1dd1369587034286cc432`. Raw runs and counters stay on MetaCentrum. B and the 18 memory caps are not final until all six evaluations pass and the existing verification/freeze requirements are met. No capped job submitted. The isolated repair branch remains the handoff; Claude's active research checkout is unchanged at 88d5e58.

## DLI-best launcher repair and recorded retry

## DLI-best infrastructure retry 26375164 — final B still pending

26374549 failed after one second before measurement. Its missing output prevents a conclusive historical shell trace; a path-string stage-guard defect was independently reproduced in the pinned container using two bind aliases. See task43/mpg/MPG_DLI_BEST_LAUNCHER_FAILURE_26374549.md. No accepted evaluation is invalidated.

Recorded infrastructure retry 26375164 submitted from pushed 2a171e8b103e510180e5261785addc209aeaa3cd, stage `$ROOT/a10-20261202/mpg-dli-alias-retry-2a171e8/`, input-manifest SHA-256 `1108efebc540f3891db490a14b9dad5d934b19ae7d33922a340f707b214b8d57`. All 13 input hashes passed. Same DLI-best snapshot, knob 7000 and 8 CPUs/96 GB/100 GB scratch/4 h. Launcher compares directory identity, reports its failing line, and PBS stdout/stderr have explicit storage destinations. No measurement policy or native binary changed. Outcome pending. Another failure stops this recovery for author review; no silent further rerun.

Budget preparation is implemented and tested but not run without all six admitted evaluations: exact snapshot hash matching, checksum-verified F metadata and its file-size sum, registered settings, B=max sampled anonymous+shared memory, and exact ceil-MiB(B+fF). It preserves the feasibility stop if B/caps cannot accommodate fixed allocations; it never invents or pads B. No memory caps frozen or capped jobs submitted. Claude's research checkout remains untouched; work continues on the isolated repair branch.

## Six-arm base admitted; measured budget review

## AUTHOR ACTION: six M-PG bases admitted; feasibility-guard review required

**Complete:** all six full-memory evaluations independently admitted, 1152/1152 consistent query-pass results. DLI-best retry 26375164 exited 0 after 00:02:14; its 12 archive hashes, host/container memory proof, sampling and shutdown passed. Failed launcher attempt 26374549 and cancelled original 26367090 remain disclosed. No further recovery job is needed.

**Measured B:** 246415360 bytes = 235 MiB (DLI-best sampled anonymous+shared peak). All six footprint metadata sums/checksums and evaluated snapshot hashes verified. The operational budget helper blocks because B < configured shared_buffers (256 MiB). No padding or bypass applied. Arithmetic proposals from the unchanged formula are documented in task43/mpg/MPG_MEMORY_BASE_REVIEW_2026-12-07.md; all complete caps exceed 256 MiB, minimum 293 MiB, but they are NOT approved caps. They describe the existing 100K validation snapshots, not a 1M result.

**Author decision:** approve the proposed guard correction (check each complete cap against configured shared_buffers, retaining measured B and the formula), or request a bounded accounting diagnostic. Startup/client headroom and 10-Hz sampling limitations are explicit. M-PG freeze and submission authorization still precede capped evaluations; no capped job submitted. The first read-only budget-tool invocation failed on isolated Python imports before data reads; corrected entrypoint and rerun preserved the same inputs and arithmetic. See the report and derived JSONs for source revisions and hashes.

Work remains isolated on fix/mpg-eval-recovery-20261207; Claude's active research checkout is unchanged. Raw results remain on MetaCentrum. Peer cross-check remains required before releasing memory-performance conclusions.

## M-PG B diagnostic submitted, 7 December 2026 (author decision: B = peak anonymous memory + shared_buffers)

Author approved the B re-definition and authorised this round. Source `46e1008` (pushed; includes Codex's repair
branch `fix/mpg-eval-recovery-20261207` fast-forwarded). Stage `$ROOT/a10-20261202/mpg-bdiag-46e1008/`, input manifest
SHA-256 `af6048eb83d3caed299a267920f078d1e9ab5382638fa9f8d56bae702702fff0`; inputs verified, the staged driver records
anonymous and shared peaks separately, shell syntax checked. Six full-memory evaluations of the admitted 100K base
snapshots at the unchanged knobs (8 CPUs, 96 GB, 100 GB scratch, 4 h): E1 26375333 (20,000), DLI-best 26375334
(7,000), HNSW 26375335 (30), CLI 26375336 (10,000), C-CLI 26375337 (5,000), IVFFlat 26375338 (probes 8). Diagnostic
reruns of the admitted 26374185, 26375164, 26374328–31, whose measurements stand as recorded. B and the 18 budgets
follow from these, as a dated note, before any capped job.

**Results so far (7 December 2026).** DLI-best 26375334, HNSW 26375335, CLI 26375336, C-CLI 26375337, IVFFlat 26375338:
exit 0, archive checksums verified, consistency gate passed, registered settings (shared_buffers 256MB), 96 GiB limit.
Peak anonymous memory: DLI-best 50,348,032; HNSW 45,895,680; CLI 49,938,432; C-CLI 50,016,256; IVFFlat 49,508,352
bytes. **E1 26375333 failed** after 00:00:01 on zenon7 with no stdout/stderr returned (exit 1), the signature of
26374549 although the stage carries the launcher-identity fix; no output directory, no measurement. Author authorised
one recorded infrastructure retry: **26375428**, same sealed stage, snapshot and knob, with explicit `-o`/`-e` storage
paths (`a10-20261202/mpg-bdiag-e1-retry-logs/`) so an early failure leaves a trace. If it fails again: stop and report.
B is not computed until E1 is measured (provisional over five arms: 50,348,032 + 268,435,456 = 318,783,488 bytes,
not frozen).

## M-PG 1M builds submitted, 7 December 2026

Author authorised. Source `0b1a2c6` (pushed); stage `$ROOT/a10-20261202/mpg-build1m-0b1a2c6/` (inputs verified; config
check: mode mpg-build, test panel, batch 20, 1M W1 plan present). One node, 8 CPUs, 96 GB, 100 GB scratch, 24 h each
(projected about 12 h for C-CLI from the 1M timing run, 1.5x rule ~18 h): E1 26375533, DLI-best 26375534, IVFFlat
26375535 (lists 316; gate in its own measure), HNSW 26375536, CLI 26375537, C-CLI 26375538. Each replays the 1M W1
plan to batch 20 with the registered memory settings, evaluates the test panel there (knob: first grid point at
mean G1 recall >= 0.90, C1), stops cleanly and writes F and the snapshot. The capped evaluations use B =
318,783,488 bytes (`mpg/MPG_MEMORY_BASE_B_2026-12-07.md`) and each snapshot's F; they need a separate authorisation.

## M-PG 1M builds (3 of 6 finished) and the A13 100M md5 check, 7 December 2026

**1M builds** (stage `mpg-build1m-0b1a2c6`): E1 26375533, DLI-best 26375534, HNSW 26375536 exit 0, every gate passed on
the 1,000-query test panel at batch 20, clean stop, archives verified. F (bytes): E1 5,684,077,882; DLI-best
6,278,718,778; HNSW 3,723,960,728. Knobs (C1 integer rule): E1 28,000 (0.9112), DLI-best 20,000 (0.9238), HNSW 30
(0.9042, first grid point). Budgets ceil_MiB(B + f·F), B = 318,783,488 bytes (f = 1 / 1/2 / 1/4): E1 5,725 / 3,015 /
1,660; DLI-best 6,292 / 3,298 / 1,801; HNSW 3,856 / 2,080 / 1,192 MiB. IVFFlat 26375535, CLI 26375537, C-CLI 26375538
running. Capped evaluations need a separate authorisation.

**A13 100M corpus.** David Procházka added the account to the `coda` project group. The SISAP 2024 file
`/auto/projects-du-praha/coda/datasets/sisap24/laion2B-en-clip768v2-n=100M.h5` (156,893,510,429 bytes; the same inode
as `sisap23/`) is readable; the group's records give md5 `9d8ee3347b1edf136b3ef38162ac05c3` (the A13.8 frozen value)
and sha256 `cdbac6d2…cfe5`. A record is not a verification: author-authorised job **26376629** (1 CPU, 4 GB, 3 h)
hashes the file in place and writes a receipt to `a10-20261202/a13-100m-md5/`. The A13 branch decision (A13.8,
deadline 2026-12-13 23:59 CET) is recorded on the Qdrant side from that receipt.

**A13 100M md5: VERIFIED** (job 26376629, elmo2-3, 920 s, finished 2026-12-07T18:37:07Z). md5
`9d8ee3347b1edf136b3ef38162ac05c3` = the A13.8 frozen value; sha256 `cdbac6d2cbc91cd0c78b01b0b869b58dce39aacced9767b57082c6e4ce63cfe5`
= the group's record; 156,893,510,429 bytes read in full. Receipt `a10-20261202/a13-100m-md5/receipt-26376629*.json`,
SHA-256 `18b92000d385d1411c843bf3916e273cac4b73a4243dd3ff474d98dae0c7a8d9`. The job's stderr shows "Cgroup memsw limit exceeded" (page-cache reclaim while streaming 157 GB under a
4 GB limit); the job completed and the hashes cover every byte. By A13.8's rule the corpus is readable with its md5
verified before 2026-12-13 23:59 CET; the branch is recorded once, on the Qdrant side.

## D-PG main staged, 7 December 2026 (not submitted)

Author authorised the D-PG main runs; design amendment in `task43/PREREGISTRATION_TASK43_DRAFT.md` (A10.3 mirror, query-range
parts). Source `d221716` (main mode; 13 D-PG tests pass locally). Stage `$ROOT/a10-20261202/dpg-main-d221716/`:
runtime 26336463, trainer and image hard-linked from `mpg-build1m-0b1a2c6` (byte-identical), `inputs.sha256`
verified; config check on the frontend (dli_best, part 0-250): mode main, set test, batches 1-20, grid to 2,000,000,
1M W1 plan (`b1521065…`) and corpus present; PBS syntax checked. Planned jobs (8 CPUs, 96 GB, 100 GB SSD per node,
24 h): DLI-best S = 1 parts 0-250, 250-500, 500-750, 750-1000; DLI-best S = 2 and S = 4 parts of 125; HNSW S = 1 0-1000;
HNSW S = 2 and S = 4 parts 0-500, 500-1000. 25 jobs.

**Submitted 7 December 2026** (author: "push and submit"; `d221716`/`6deaa69` pushed). DLI-best S = 1: 26377786
(0-250), 26377787 (250-500), 26377788 (500-750), 26377789 (750-1000). DLI-best S = 2: 26377790–97 (parts 0-125 …
875-1000 in order). DLI-best S = 4: 26377798–805 (same order). HNSW S = 1: 26377806 (0-1000). HNSW S = 2: 26377807
(0-500), 26377808 (500-1000). HNSW S = 4: 26377809 (0-500), 26377810 (500-1000).

## F-PG primary wave 1 submitted, 7 December 2026

Author: F-PG frozen (7 December), primary in two waves. Job list `tools/fpg_window_plan.py` (the window plan as code)
→ `$ROOT/a10-20261202/fpg-primary-834d2c8/jobs.json` (SHA-256 `e99ffdf80a552acd8f6fe3a571ba31957f8df3663be1f434041e9473ceefe457`):
250 jobs over 78 cells, projected 3,070 node-hours (4,605 with the 1.5 factor), largest window 23.95 h.
Stage `$ROOT/a10-20261202/fpg-primary-834d2c8/` (source `834d2c8`, pushed; runtime 26336463, trainer, image and
admissions hard-linked from `fpg-timing1m-72b1224`; `inputs.sha256` verified; config checks: W1 HNSW
`test_ind_0.003` b10 part 0-500 and W2 C-CLI `test_ind_0.01` b0-6; PBS syntax). **Wave 1 = the first window of every
cell: 78 jobs, 26378907–26378984** (8 CPUs, 96 GB, 100 GB SSD, 24 h each; projected 1,080 node-hours, 1,620 with the
1.5 factor); the list with each job's cell and window is `$ROOT/a10-20261202/fpg-primary-wave1-submissions.tsv`.
Wave 2 (172 jobs) waits for every wave-1 gate and a timing check against the projection.

## M-PG 1M builds: CLI finished (4 of 6), 7 December 2026

CLI 26375537 exit 0 (4 h 59 min), every gate passed (membership 21, independent global oracle 1,000, exhaustive
global and shard 1,000 each, named plans 18, accounting 18,000), clean stop, `SHA256SUMS` verified. F = 2,088,394,927
bytes. Knob (C1 integer rule, batch 20, 1,000 test queries): 20,000 (mean G1 recall 0.9150; 14,000 gives 0.8865).
Budgets ceil_MiB(B + f·F), B = 318,783,488 bytes: 2,296 / 1,300 / 802 MiB (f = 1, 1/2, 1/4). IVFFlat 26375535 and C-CLI
26375538 still running.

## M-PG 1M builds: IVFFlat finished (5 of 6), 7 December 2026

IVFFlat 26375535 exit 0 (END 21:26:49Z), every gate passed (membership 21, independent global oracle 1,000,
exhaustive global and shard 1,000 each in IVFFlat's own measure, named plans 10, accounting 10,000), `SHA256SUMS`
verified. F = 3,332,448,664 bytes. Knob (C1 integer rule, batch 20, 1,000 test queries): probes 8 (mean G1 recall
0.9395; 4 gives 0.8758). G1 recall at probes = lists (316) is 0.9983, recorded, not gated (author decision of
7 December). Budgets ceil_MiB(B + f·F): 3,483 / 1,894 / 1,099 MiB. C-CLI 26375538 still running.

## M-PG 1M builds complete (6 of 6) and D-PG main outcome, 8 December 2026

**C-CLI 26375538** exit 0 (END 2026-12-08T00:05:24Z), every gate passed (membership 21, independent global oracle
1,000, exhaustive global and shard 1,000 each, named plans 18, accounting 18,000), `SHA256SUMS` verified. F =
2,280,186,031 bytes. Knob (C1 integer rule, batch 20): 7,000 (mean G1 recall 0.9270; 5,000 gives 0.8998). Budgets
ceil_MiB(B + f·F): 2,479 / 1,392 / 848 MiB. All six 1M builds have passed; the 18 capped evaluations await the
author (and the B question of `mpg/MPG_CLI_QUERY_MEMORY_NOTE_2026-12-07.md`).

**D-PG main parts: 24 of 25 passed.** Every part 26377786–808 and 26377810 exit 0 with `gates.json` pass and no
FAILED.json (walltimes 1 h 57 min to 10 h 6 min, all under 24 h). **26377809 (HNSW, S = 4, queries 0–500) failed:**
exit 1 after 18 s on head node zenon12 (nodes zenon12, zenon54, haldan14, haldan3), no output directory and empty
PBS stdout/stderr, the signature of the undiagnosed early exits 26375333 and 26374549. No rerun has been submitted;
a rerun needs the author's go and will be recorded as the rerun of 26377809.

## D-PG rerun and M-PG B measurement at 1M submitted, 8 December 2026

**D-PG rerun of 26377809** (HNSW, S = 4, queries 0–500; author: go): **26395824**, same stage `dpg-main-d221716`
(inputs verified), `select=4:ncpus=8:mem=96gb:scratch_ssd=100gb:cpu_vendor=amd:cl_zenon=False`, `place=scatter`,
24 h, explicit `-o/-e` in `$ROOT/a10-20261202/dpg-main-rerun-logs/`. Reason: the instant failure on head node zenon12;
the author excluded the zenon cluster as a placement choice (D-PG requires one AMD cluster, no CPU model). Cause not
determined from the PBS records: `tracejob` does not reach the server logs from the frontend; 26377809 had empty
stdout/stderr. Of the earlier instant exits, 26375333 ran on zenon7, while 26374549 ran on galdor12 (diagnosed then as
the stage-path check under `/auto` vs `/storage`, fixed with `-ef` in the M-PG scripts).

**M-PG B at 1M** (dated amendment of 8 December; author authorised the measurement): full-memory evaluations of the
six 1M builds at their frozen knobs, 3 passes over the 1,000 test queries at batch 20, anonymous and shared memory at
10 Hz, stage `mpg-bdiag-46e1008` (inputs verified), 8 CPUs, 96 GB, 4 h each: E1 26396385 (28,000), DLI-best 26396388
(20,000), IVFFlat 26396391 (8), HNSW 26396392 (30), CLI 26396393 (20,000), C-CLI 26396395 (7,000).

## Page-leak re-measurement prepared, 8 December 2026 (author: go; not a Task 4.3 job)

**Build: no new build needed.** The verified `vector.so` SHA-256 `942be0a8b9466b334d2291baf2aaa3656b4fd8d3b607d658298eb7fe850f3400`
(stage `stage-pg-best-const-postfix`, revision `75b2318`, the accepted post-fix pilot binary) was built from this
branch's lineage: `f363072` contains the three fix commits (b658474, c97983c, 9400b52), native code is identical
between `f363072` and `75b2318`, and the binary carries the options `recycle_drained_buffer`,
`recycle_buffer_anchors` and `recycle_metadata`. Rebuilding would reproduce it; the 1 h build job was not submitted.

**Driver:** branch `engineering/page-leak-remeasure-20261208` (from `engineering/dli-best-20261127`), commit
`f56c217`: `--recycle-drained` and allocator `recycle-drained` in `run_temporal_level4.pbs`; the 5.5M gate job
25828252 has left PBS history, so this mode records the completed 10M runs 25828450 and 25840511 as its resource
evidence. **Local test** (100K synthetic stream, 20 publications, the stage's runtime and binary, `--unpinned-fixture`,
not evidence): postings-only 19,106 unclassified unreachable pages (the audit's 100K count), with drained reuse 0,
fallback 1,002 protected, index 395 → 264 MB; driver and independent validators pass for both.

**Stage:** `postgresql-native-temporal-dli-20261121/stage-page-leak-f56c217.T9BIi3Zx` (`DEPLOYMENT.SHA256`
`9ffe8049cc930b04d002b49320dc3f4c3787e71e6a5af27b8db6c4bf86607b55`; SIF, PostgreSQL runtime, Python, wheels and
queries byte-identical to the 10M stage of 25840511, vector.so to the post-fix stage). Job, not yet submitted: 10.12M
rows, allocator `recycle-drained`, 8 CPUs, 96 GB, 400 GB SSD, 24 h. Pass: unclassified unreachable pages = 0 with the
1,002 build-time fallback pages protected (census reconciled by the validator), against 2,039,405 before the fix.
No Task 4.3 binary, stage or job is touched.

**Submitted 8 December 2026** after the push of `f56c217` (author: "push"): **26399688** (`pg-dli-pageleak`, 8 CPUs,
96 GB, 400 GB SSD, 24 h, q_1d), from `postgresql-native-temporal-dli-20261121/` with the stage above, canonical
corpus `results/sisap23-matched-final-20261028-01/corpus.f16le` (15,544,613,376 bytes; pinned by the driver),
`DLI_TEMPORAL_ROWS=10120191`, `DLI_LEVEL4_ALLOCATOR=recycle-drained`. Output `runs/26399688.pbs-m1.metacentrum.cz/`.

## M-PG capped evaluations submitted, 8 December 2026

Authorised by the author once the final B (423,067,648 bytes; `mpg/MPG_MEMORY_BASE_B_1M_2026-12-08.md`) and its
budgets were committed (`04aa3d7`); every cap holds B (smallest 902 MiB). Stage `mpg-bdiag-46e1008` (inputs verified),
8 CPUs, memory request = the budget in MiB (the author's exception to 96 GB), `EXPECT_LIMIT` = the budget in bytes (the
job verifies its cgroup limit), 100 GB SSD, 24 h. 18 jobs, 26399722–26399739, in order E1, DLI-best, HNSW, IVFFlat,
CLI, C-CLI, each at f = 1, ½, ¼; the list with arm, knob, f, MiB and bytes is
`$ROOT/a10-20261202/mpg-capped-submissions.tsv`.

## F-PG wave 1: eight W2 jobs failed their membership gate, 8 December 2026 — STOPPED (no rerun, no wave 2)

Eight wave-1 jobs exited 1, all on **W2** (the delete workload), each at its in-job membership gate during replay,
before its evaluated window was complete:

| Job | Arm | Set | Window | Last ledger batch | Gate |
|---|---|---|---|---:|---|
| 26378915 | E1 | ind_1 | b0–20 | 8 | quiescent index postings differ from live heap IDs |
| 26378928 | DLI-best | ind_1 | b0–19 | 4 | same |
| 26378929 | DLI-best | ind_0.3 | b0–20 | 14 | same |
| 26378930 | DLI-best | ind_0.1 | b0–20 | 4 | same |
| 26378931 | DLI-best | ind_0.03 | b0–17 | 8 | same |
| 26378932 | DLI-best | ind_0.01 | b0–10 | 8 | same |
| 26378968 | CLI | ind_0.3 | b0–11 | 8 | unexpected protected or unmatched posting in the clean smoke |
| 26378983 | C-CLI | ind_0.03 | b0–5 | 4 | same |

**Mechanism (as R3 Constant-R, `r3_replication/DLI_BEST_CONSTANT_R_TID_AUDIT.md`):** after each batch's deletes the
F-PG runner (`task43_temporal_batch.py`, and the CLI path) runs one `VACUUM (INDEX_CLEANUP ON)`; VACUUM skips pruning a
heap page whose cleanup lock it cannot take, leaving index postings for deleted rows, and the gate (postings = live
heap IDs) correctly stops. R3 fixed this with a logged, bounded VACUUM follow-up before publication (gate kept); the
F-PG runner never received it, and the 100K F-PG rehearsal covered W1 only. The gates did their job: no wrong row was
recorded. Every other wave-1 job that has ended exited 0; 48 are still running. **Stopped by the wave rule:** no
rerun and no wave 2 until the author decides.

## F-PG continuation 1 submitted, 8 December 2026 (re-plan approved; fixed runner)

Author: push and the re-plan (`fpg/FPG_REPLAN_2026-12-08.md`) approved. Stage `$ROOT/a10-20261202/fpg-primary-74f4330/`
(source `74f4330`, pushed: the delete-cleanup retry; runtime 26336463, trainer, image and admissions hard-linked from
`fpg-primary-834d2c8`; `inputs.sha256` verified). Plan regenerated at 13:24 UTC from wave 1's status
(`fpg-primary-plan/w1status-20261208T1324.json`, `replan-20261208T1324.json`, `tools/fpg_wave_status.py`,
`tools/fpg_replan.py`): 362 jobs, 4,213 node-hours. **Submitted now: the remainder of the 32 cells whose first window
has ended** (24 complete; the 8 gate-stopped W2 windows resume from their stopping batch, a recorded resume of
26378915, 26378928–32, 26378968 and 26378983): **64 jobs, 26399958–26400022**, 734 projected node-hours, longest window
16.0 h; list with cell, window and query range in `$ROOT/a10-20261202/fpg-primary-cont1-submissions.tsv`. The 46 cells
still running (22 projected to be cut at 24 h) are planned from their actual cut points when they end, after
recovery with `tools/fpg_recover.py`. After the first resubmitted windows have run about 6 h, their measured per-batch
times are compared with the plan (author's guard on the straight-line fit).

## M-PG capped evaluations complete; first analysis output committed, 8 December 2026

All 18 capped evaluations 26399722–739 **exit 0, SHA256SUMS verified, cgroup limit equal to the budget, consistency
gate passed**; recall in every pass equals the uncapped recall at the knob (walltimes 5 min to 1 h 7 min). Input list
`$ROOT/a10-20261202/task43-analysis-mpg/mpg_inputs.json` (SHA-256 `510f7f94…e3c5`; complete) and first-analyzer output
`MPG.json` (SHA-256 `b64713bd…c713`), committed before the Qdrant side opens it. The analysis recomputes B =
423,067,648 bytes from the six full-memory runs and confirms every capped budget equals ceil_MiB(B + f·F). No M-PG
number is reported before the independent analyzer agrees.

## F-PG wave 1: a ninth W2 gate stop, resumed, 8 December 2026

**26378980** (C-CLI, W2, `test_ind_1`, window b0–9) exited 1 after 12 h 27 min with the CLI membership check
("unexpected protected or unmatched posting in the clean smoke"), the same delete-cleanup mechanism as the eight W2
stops. Batches 0–8 are complete (9 evaluated runtime lines, SHA256SUMS written); batch 9 wrote no row. Under the
approved rule it is admitted for batches 0–8 and resumed from batch 9 on the fixed runner (stage
`fpg-primary-74f4330`), a recorded resume of 26378980: **26406184** (batches 9–17, projected 15.4 h) and **26406185**
(18–20, 10.0 h), plan `fpg-primary-plan/replan-20261208T1759.json`; list `fpg-primary-cont2-submissions.tsv`.

## Page-leak job 26399688 failed at start; fix staged, rerun pending the push, 8 December 2026

26399688 exited 1 after 1 s on elmu1-9 (`pg-dli-pageleak.o26399688`: "line 37: allocator: unbound variable"): the
recycle-drained gate check added in `f56c217` read `$allocator` before the script set it, under `set -u`. No output
directory, no data. Fix `778b276` on `engineering/page-leak-remeasure-20261208` sets the allocator first; the
preamble was run locally under `set -euo pipefail` with the job's variables (recycle-drained passes; the append and
recycle modes still require their gate), and the resource-evidence block was run on its own. New stage
`stage-page-leak-778b276.yR25wa4x` (`DEPLOYMENT.SHA256` `6b6e7d42f75f60b43b53240c63d9b7ccea7bb7b56931652f6d5a21ea0b608fe8`;
binaries and inputs byte-identical to the previous stage). The rerun of 26399688 is submitted after the push of
`778b276`. **Submitted 8 December 21:36 UTC** (author: "push and submit"): **26407830**, the recorded rerun of
26399688, same resources (8 CPUs, 96 GB, 400 GB SSD, 24 h), output `runs/26407830.pbs-m1.metacentrum.cz/`.

## F-PG: first walltime recovery, one instant failure rerun, walltime check, 8 December 2026 (22:53 UTC)

- **Recovery:** wave-1 window 26378907 (W1 E1 `test_ind_1`, b0–18) was killed at 24 h (exit −29), as projected.
  `tools/fpg_recover.py`: batches 0–17 admitted, batch 18 half-written and excluded; RECOVERY.json SHA-256
  `00e1c717…c4dc`, post-hoc SHA256SUMS `55b0d7d7…ed91` (verified). Its remainder (from batch 18) enters the re-plan
  with the other cut windows.
- **Instant failure:** continuation job 26400002 (W1 HNSW `test_cor_0.01`, b11–13) exited 1 after 1 s on zenon12,
  with no output directory and no PBS stdout/stderr, the same node and signature as D-PG 26377809. **Rerun 26408827**
  (recorded rerun of 26400002) with `cl_zenon=False` and explicit `-o/-e` in `fpg-rerun-logs/`, as the author's
  remedy for 26377809; list `fpg-primary-rerun1-submissions.tsv`. Cause not determined (no logs on that node).
- **Walltime check** (all F-PG windows running at 22:53 UTC; status `fpg-primary-plan/allstatus-20261208T2253.json`,
  per-batch fits over every window of a cell): 64 project within 24 h, including all 53 running continuation jobs;
  17 project beyond 24 h, all of them wave-1 windows already on the approved cut list, to be recovered and resumed.

## Placement: zenon cluster excluded, 9 December 2026 (author's placement decision)

The author asked to exclude only zenon12 and zenon7 (every instant exit with empty logs started there: 26375333 on
zenon7, 26377809 and 26400002 on zenon12; jobs on zenon18/28/33/54 completed normally) with the narrowest exclusion
PBS supports. MetaCentrum's documentation (PBS resources page) documents only cluster-level exclusion
(`cl_NAME=False` or `cluster=^NAME`, "not possible to combine conditions" otherwise) and no single-node exclusion; the
only vnode example is a positive selection. zenon12 and zenon7 are in cluster `zenon` (59 vnodes,
`resources_available.cluster = zenon`). So the `zenon` cluster is excluded, as the author allowed, recorded as a
placement choice: every new F-PG submission carries `cl_zenon=False`, and `qalter` added it to the 8 jobs still
queued (26400018–26400022, 26406184, 26406185, page-leak 26407830); resources otherwise unchanged. Draft report to
MetaCentrum support (not sent): `task43/METACENTRUM_SUPPORT_DRAFT_2026-12-09.md`.

## F-PG walltime recoveries, 8 December 2026 (overnight monitor)

`tools/fpg_tick.sh` runs every 30 min (states, recoveries, new failures; handled failures listed in
`fpg-primary-plan/handled-failures.txt`). Recovered with `tools/fpg_recover.py` at 23:53 UTC:
- **26378921** (W1 DLI-best `test_ind_0.3`, b0–20): batches 0–18 admitted, 19 half-written and excluded.
- **26378922** (W1 DLI-best `test_ind_0.1`, b0–20): batches 0–13 admitted, 14 excluded.
- **26378944** (W2 HNSW `test_ind_0.03`, b0–17), recovered 00:50 UTC 9 Dec: batches 0–15 admitted, 16 excluded.
- **26378945** (W2 HNSW `test_ind_0.01`, b0–7), recovered 00:50 UTC 9 Dec: batches 0–6 admitted, 7 excluded.
- **26378948** (W1 IVFFlat `test_ind_0.1`, b0–18), recovered 01:50 UTC 9 Dec: batches 0–16 admitted, 17 excluded. Its
  job script had already written SHA256SUMS when PBS ended it (exit −29), so `fpg_recover.py` now verifies and keeps a
  job-written manifest and only adds RECOVERY.json (SHA-256 `5b6eb535…99ca`, which records "written by the job").
- Recovered 02:20 UTC 9 Dec (post-hoc SHA256SUMS): **26378957** (W2 IVFFlat `test_ind_0.03`) batches 0–17, 18
  excluded; **26378958** (W2 IVFFlat `test_ind_0.01`) 0–14, 15 excluded; **26378959** (W1 CLI `test_ind_1`) 0–6, 7
  excluded; **26378960** (W1 CLI `test_ind_0.3`) 0–6, 7 excluded; **26378961** (W1 CLI `test_ind_0.1`) 0–9, 10
  excluded.
- Recovered 02:50 UTC 9 Dec: **26378964** (W1 CLI `test_ind_0.003`) batches 0–4, 5 excluded; **26378965** (W1 CLI
  `test_cor_0.1`) 0–6, 7 excluded; **26378966** (W1 CLI `test_cor_0.01`) 0–5, 6 excluded (job-written SHA256SUMS kept).

## D-PG rerun 26395824: complete data, exit 1 at the stop check — for the author's decision, 9 December 2026

26395824 (rerun of 26377809: HNSW, S = 4, queries 0–500; luna203 head, fobos6, adan20, adan26) measured all 21
batches (last batch 20 at 1,000,000 live), wrote `hnsw/driver_complete.json`, **gates.json pass** (membership 84,
independent global oracle 10,000, named plans 880, accounting 110,000), 110,000 rows (500 × 11 × 20), and
**SHA256SUMS verifies**. It then exited 1 ("stop failure: not every node recorded a clean server stop"): STOP was
written at 02:13:46 UTC and all four nodes wrote their `.stopped` markers by 02:14:46 UTC, but the head-node
launcher did not see them and waited its 1,800 s stop timeout (END 02:43:54 UTC). The cause is presumably delayed
shared-storage visibility on the head node (inference, not proven). No rerun is submitted; whether this part is
admitted (as Qdrant admitted runs that failed only after their data were complete, A14.6) is the author's decision.

## F-PG per-node timing check, 9 December 2026 (02:55 UTC; author's guard on the straight-line fit)

51 running continuation, resume and rerun windows, each projected from its own measured per-batch times (26 with at
least two of their own batches) or, with fewer, from its cell's fit: **50 within 22 h; one flagged.** **26400022**
(W2 C-CLI `test_ind_0.01`, b7–20, on adan33): replay of batches 0–6 took about 1,600 s, its first evaluated batch
(7) 6,166 s, against 2,624–3,352 s per batch in wave-1 window 26378984 on the same 100K-live W2 cell; at that pace
the window projects to about 24.4 h and will be cut near batch 19–20. It is the cell's only remaining window, so
nothing remains to re-split before it; it is recovered at its cut and its remainder resumed (never extended). Cause
of the 2× slower batch (node or batch) not determined.
- Recovered 07:13 UTC 9 Dec: **26378972** (W1 C-CLI `test_ind_1`) batches 0–7, 8 excluded; **26378973** (W1 C-CLI
  `test_ind_0.3`) 0–7, 8 excluded; **26378976** (W1 C-CLI `test_ind_0.01`) 0–6, 7 excluded; **26378978** (W1 C-CLI
  `test_cor_0.1`) 0–6, 7 excluded. Every wave-1 window has now ended: 47 complete, 18 cut at walltime (all recovered),
  9 gate-stopped (all resumed), 4 of them aged out of PBS history.

## F-PG continuation 3 submitted, 9 December 2026 (07:17 UTC; re-plan approved)

Plan regenerated from wave 1's final state (`fpg-primary-plan/w1status-20261209T0717.json`,
`replan-20261209T0717.json`): 285 jobs, 3,345 node-hours for all cells; the 39 cells not already covered by
continuations 1 and 2 (the cut cells and the cells whose wave-1 window finished after the 13:24 plan) need **219 jobs,
2,586 projected node-hours, longest window 16.0 h**. The 9 cells whose wave-1 jobs aged out of PBS history are all
covered by continuation 1 (checked). **Submitted: 26413146–26413365** (219 jobs; 8 CPUs, 96 GB, 100 GB SSD, 24 h,
`cl_zenon=False`) from stage `fpg-primary-74f4330`; list `fpg-primary-cont3-submissions.tsv`.

## Page-leak re-measurement at 10M: PASS, 9 December 2026

**26407830** (rerun of 26399688; branch `engineering/page-leak-remeasure-20261208` `778b276`, fix binary
`942be0a8…`, allocator recycle-drained) exit 0 in 2 h 42 min; COMPLETE written; ARTIFACTS.SHA256 verified; driver and
independent validators `passed` (10,120,191 rows, 2,024 publications). Final census (generation 2,025):
**unclassified unreachable pages 0** (pass criterion; before the fix 2,039,405), fallback 1,002 protected, main pages
3,138,110 (before: 4,905,252), reusable 1,107,663, active postings 2,028,519, pending retired 0; index 25,707,397,120
bytes (before: 40,183,824,384 peak). PBS memory used 93.4 GiB of the 96 GB request (the earlier runs requested 192 GB).
validation.json SHA-256 `3c63fd9d…3402`, independent-validation.json `183146f1…a8f`, ARTIFACTS.SHA256 `9fcdc537…bc7`.
Engineering measurement (level E); it touches no Task 4.3 binary or result.

## 9 December 2026, morning: author decisions recorded

- **D-PG 26395824 admitted** under the dated stop-check admission note (protocol); not resubmitted. Launcher stop check
  made robust (polls markers with fresh listings, settles, terminates hung pbsdsh workers, `nodes/stop_record.json`);
  14 D-PG tests pass. All 25 D-PG main parts are now admissible.
- **Page-leak 26407830** reported as a pass with the memory caveat: PBS peak 93.4 GiB of the 96 GiB request. Any rerun,
  or use at 100M scale, needs a larger memory request, recorded as a deviation.
- **A14.3 independent job 26413368**: submitted with 8 CPUs before the author's message set "4 CPUs, ≤ 12 h"; reduced
  with `qalter` to 4 CPUs while still queued (96 GB, 12 h).

## D-PG first analysis submitted, 9 December 2026

All 25 D-PG main parts are admissible (26377809 replaced by its admitted rerun 26395824). Job **26415851**
(`tools/task43_analyze.pbs`, STUDY=dpg; 4 CPUs, 96 GB, 12 h, zenon excluded): builds the input list with
`tools/task43_make_inputs.py` (stops if not complete) and runs `analyze_task43.py dpg`; stage
`task43-analysis-stage-43837e2`. Its input-list and output hashes go into the cross-check request before the Qdrant
side opens them.

## 9 December 2026, afternoon: author decisions recorded

- **A14.3 released** after the independent agreement (Qdrant `RESULTS_A14_3_DISTRIBUTED_CLI.md`, `5b0770b90`).
- **Merge policy:** no rebase ever; no merge of `engineering/merge-prep-20261209` and no upstream update before the
  results freeze; stay on PostgreSQL 18.6 / pgvector 0.8.7 (`f37c13f`). Task 4.3 stays on the unchanged build.
- **Cross-check order:** M-PG now (input list and output hashes in the request), D-PG when 26415851 ends, F-PG after the
  remainder ends; the Qdrant side's output is opened only after it has committed its own hash.
- **A13 queue:** if the scheduler keeps starting these 8-CPU jobs ahead of Qdrant's 16-CPU A13 pilots for more than
  about a day, tell the author (holding some of these jobs only on his say-so).

## D-PG first analysis complete, 9 December 2026

Job 26415851 exit 0 (5 min 48 s): input list complete (25 of 25 parts admitted), output `DPG.json` (18 rows of Family
D-PG; the 6 S = 8 rows "not run" by design). Input-list SHA-256 `7eeb42fa…1b09`, output `8d9e4bbb…7d6f`, in
`$ROOT/a10-20261202/task43-analysis-dpg-43837e259613-26415851.pbs-m1.metacentrum.cz/`; both in the cross-check request
before the Qdrant side opens them. No D-PG number is reported before the independent analyzer agrees.

## D-PG independent check AGREES; placement deviation found in the latency rows, 9 December 2026

**Agreement (Qdrant side, 9 December):** its independent output `t43-independent-qdrant/DPG_independent.json`
(SHA-256 `9a895284…0ced`) was committed before it opened `DPG.json` (`8d9e4bbb…7d6f`); 18 comparisons, 618 values,
0 disagreements at 1e-9, identical decisions. It adapted to this side's input format under its own dated note (`dir`,
query ranges, per-file admission against `sha256sums_sha256`).

**Finding (raised by the Qdrant side, investigated here):** five latency comparisons have R outside their own 95%
interval — DLI-best S=2/S=1 (3.677 [3.692, 4.010]), HNSW S=2/S=1 (26.675 [9.674, 20.789]), DLI-best/HNSW at S=2
(1.388 [1.882, 4.031]), HNSW S=4/S=1 (47.316 [26.560, 40.217]), DLI-best/HNSW at S=4 (0.886 [1.041, 1.574]); work
rows are unaffected. **Cause:** query-range parts of one (arm, S) ran on different node sets, and those node sets span
several clusters and sites, against the protocol's "require all allocated nodes to be in one AMD cluster" (the job
script requested `cpu_vendor=amd` with `place=scatter` but no cluster constraint, so the requirement was not enforced).
HNSW per-query client latency at the first grid point differs by part: S = 2, queries 0–500 on hildor1+hildor2
2.47–2.56 ms median against queries 500–1000 on haldan11+halmir24 38.5–39.4 ms; S = 4, 0–500 on
luna203+fobos6+adan20+adan26 23.5–23.7 ms against 500–1000 on zenon54+farin4+haldan1+haldan14 68.5–69.5 ms
(batches 5, 10, 20). Most DLI-best S = 4 parts also mix two or three clusters. The per-batch latency is then a median of
a mixture of host-dependent distributions, which resampling moves between the modes; the latency comparisons measure
placement as much as the index. **Work comparisons count scored vectors and are not affected.** Decision for the author
before any D-PG latency row is reported: report the 6 run latency rows as not interpretable (placement deviation, a
stated limitation) with the work rows as the D-PG result, or rerun the D-PG parts with every node of a job in one
cluster (a single-cluster select), as a recorded rerun under a dated note.

## Delete-cleanup fix: evidence from the cluster, 9 December 2026 (13:15 UTC)

Across the 15 completed W2 continuation and resume windows on the fixed runner (including both resumes of 26378980,
26406184–85, exit 0), 290 delete batches recorded a cleanup ledger: in **24 batches (8%) the ordinary VACUUM left
postings of deleted rows** (1,484 in total), **one recorded retry removed them every time**, and **no batch stayed
unresolved**; the membership gate passed in every batch. Without the retry each of those 24 batches would have stopped
its window at the gate, as in wave 1.

## D-PG single-cluster rerun submitted, 9 December 2026 (author authorised; dated note `4ef1a95` committed first)

- **Placement test:** three 4-chunk test jobs (26424092–94, 1 CPU, 1 GB, 5 min) with `-l place=scatter:group=cluster`
  were each placed on four distinct nodes of one cluster (elmu1-4/5/7/8, elmu1-4/7/9/11; `resources_available.cluster
  = elmu1` for every node), so the constraint keeps every chunk of a job in one cluster on MetaCentrum.
- **Rerun:** 25 parts, **26424103–26424127**, from the original stage `dpg-main-d221716` (inputs verified), same arms,
  S, query ranges and per-node resources (8 CPUs, 96 GB, 100 GB SSD, 24 h); placement `place=scatter:group=cluster`
  plus `cl_zenon=False` (the author's earlier placement decision). Lists: originals `dpg-main-original-parts.tsv`
  (26377786–26377810 with 26395824 for 26377809), reruns `dpg-main-rerun-submissions.tsv` (job, arm, S, queries).
- **Before any latency is used:** `tools/dpg_rerun_check.py` compares every rerun part's per-query `scored_total` and
  `recall30_g1` with the original part's (exit 1 on any difference) and reports each part's hosts, clusters and median
  `shard_client_ns − shard_server_ns` per shard. Fallback date: 2 January 2027.

## F-PG input list ready for the remainder; admission dry run, 9 December 2026 (~16:00 UTC)

`tools/task43_make_inputs.py fpg` now reads every `fpg-primary-*-submissions.tsv` (wave 1, continuations 1–3, resumes,
reruns), admits each window's completed batch prefix (complete, walltime-recovered, or gate-stopped before the stop),
lists the one window replaced by a recorded rerun (`FPG_REPLACED = {26400002: 26408827}`; the gate-stopped and cut
windows are not replaced) and checks **coverage**: in each of the 78 cells (workload, arm, sets) every batch 0–20 must
be covered by admitted windows whose query ranges tile one range from 0, with no gap or overlap. The list is
`complete` only when nothing blocking is missing and coverage has no problem. **Dry run (admission only, no statistic
computed, output not kept):** 148 windows admitted (complete, walltime-recovered 18, gate-stopped 9), 216 not yet
admitted (running or queued), 1 replaced; **40 of 78 cells fully covered, no overlap, no query-range gap; the only
problem is batches not yet run**. The real list is built when the last window ends.

## Per-node timing check, 9 December 2026 (16:50 UTC)

Status `fpg-primary-plan/w1status-20261209T1650.json` (continuations 1 and 3). 150 windows running; 134 of them
(recent continuation-3 starts) have not yet finished their prefix replay, so they have no evaluated batch to project
from. Of the 16 with measured batches, projected by elapsed walltime + remaining batches × the largest of the last
three measured batch times, **only 26400022 (W2 C-CLI ind_0.01 b7–20, adan33) passes 22 h: 17.8 h used, batch 16
done, 24.1 h projected**, as at the previous check; it will be cut at 24 h, recovered and its remainder resumed. Account:
152 running, 91 queued, 1 held (a Qdrant A13 pilot). Qdrant's A13 pilots: E1 and CLI finished, DLI-best and C-CLI
running; not starved.

## D-PG single-cluster rerun: work check FAILED on the first part; queued parts held, 10 December 2026 (~00:15 CET)

The first finished rerun part, **26424107 (DLI-best S = 2, queries 0–125, haldan11 + haldan4, exit 0)**, was
compared with its original **26377790** (halmir24 + grogu6) under the dated note's check (identical
`config-dli_best.json`, SHA-256 `b7c9db48…`): **35,770 of 45,000 rows differ in `scored_total`** (new/old ratio median
1.0000, range 0.846–1.153; every batch 1–20 and every budget; e.g. batch 1, query 0, budget 1,000: 7,475 → 7,476,
shard 0 index scored 3,860 → 3,861) and **161 rows differ in `recall30_g1`**. Work is therefore **not deterministic
across D-PG runs of DLI-best**, contrary to the note's premise; the likeliest source is the per-shard DLI-best build
inside each job (as for the HNSW build note), not placement — not yet established. The shard round-trip gap of the
new part is as expected (median `shard_client_ns − shard_server_ns` 1.10 and 1.44 ms). **Per the note, the rerun is
stopped and returns to the author:** the 10 still-queued parts (26424115–26424122, 26424126–26424127: all S = 4) were
**held with `qhold`** (reversible; not deleted); the 14 running parts are left to finish (no data is used; they will
show whether the S = 1 and HNSW parts reproduce). The agreed work cells are unaffected (they come from the originals).

## Training nondeterminism diagnosed (D-PG rerun failure; F-PG split cells), 10 December 2026

[TRAINING_NONDETERMINISM_2026-12-10.md](TRAINING_NONDETERMINISM_2026-12-10.md): the D-PG rerun's work difference
starts at the first trained model, on identical input (same export, sample, seed, threads, versions). Locally, with the
sealed trainer: 4-thread training gave 3 distinct models in 8 runs on one machine; 1 thread is reproducible per CPU
kernel path but differs between AVX2 and non-SIMD; k-means is reproducible. Cause: torch training arithmetic (thread
reduction order and CPU kernels), not seeds. In F-PG, 67 of 78 cells are split across windows; replays reproduce the
live data and the CLI/C-CLI models but not the E1/DLI-best models. Diagnosis only; options listed for the author.
Tool: `tools/train_determinism_check.py`. The D-PG S = 4 parts stay held.
- **10 December, 00:45 UTC — three more D-PG rerun parts finished (exit 0), work compared with the originals (no data
  used):** 26424108 (DLI-best S = 2, 125–250) 35,348 of 45,000 `scored_total` differ, 98 recall; 26424111 (500–625)
  **4,211** differ, 58 recall; 26424114 (875–1000) 35,716 differ, 225 recall. Shard round trips 0.97–1.41 ms. The
  low-difference part had one shard on the same CPU model in both runs (original adan43 EPYC 9554 + haldan1 EPYC 9555;
  rerun haldan10 + haldan14, both EPYC 9555), consistent with the CPU-kernel effect of the diagnosis note.
- **10 December, 03:45 UTC — all 15 unheld D-PG rerun parts finished (exit 0).** Work comparison (no data used): DLI-best
  reproduces exactly (0 differing rows) in the three parts whose shards ran on the same Zen generation as the
  originals (26424103, 26424104, 26424110) and differs in the other nine (4,195–46,699 rows); HNSW differs in almost
  every row (unseeded). Table and revised options in the diagnosis note §5. The 10 S = 4 parts stay held.

## F-PG remainder: all continuation-3 windows done; one window hung, 10 December 2026 (09:35 UTC)

Monitor gap: the SSH control connection closed at about 05:15 UTC and was reopened at 09:28 UTC; no tick ran in
between. At 09:28: **continuation 3 complete (219 of 219, exit 0)**; continuation 2 complete; **26400022** (W2 C-CLI
ind_0.01 b7–20, adan33), projected to pass 24 h, **finished on its own, exit 0, walltime 23:19:24** — no recovery
needed. **26399984 (W1 HNSW `test_ind_0.01`, window b19–20, adan41) is hung:** started 8 December 23:00:44 UTC, PBS
still shows it running 34.5 h later (24 h walltime, `run_count` 1, no `resources_used` reported), and its output has
not changed since 8 December 23:26:50 (prefix replay at batch 7 of 18; `rows.jsonl` empty, `driver.log` empty). Not
an instant failure, not a gate stop and not a walltime cut, so under the monitor rules it is recorded and reported,
not deleted or resubmitted (author decision: `qdel` and a recorded rerun of the window from the same stage).
- **10 December, 09:45 UTC — author decision: delete 26399984 and rerun.** `qdel` and `qdel -W force` both refused
  ("Server could not connect to MOM": adan41 unreachable), so the stale record stays until MetaCentrum clears it; it
  writes nothing. **Recorded rerun 26437703** (W1 HNSW `test_ind_0.01` b19–20) from stage `fpg-primary-74f4330`, same
  resources plus `cl_zenon=False`, 24 h, logs `fpg-rerun-logs/rerun-of-26399984.{out,err}`; appended to
  `fpg-primary-rerun1-submissions.tsv`; 26399984 added to `handled-failures.txt` and to `FPG_REPLACED` in
  `tools/task43_make_inputs.py`. It is the last F-PG window.

## F-PG completed-jobs record, 10 December 2026 (10:00 UTC)

Admission dry run of `tools/task43_make_inputs.py fpg` (no statistic computed, output not kept): **362 windows
admitted** — wave 1: 51 complete, 18 walltime-recovered, 9 gate-stopped (admitted before the stop); continuation 1:
62; continuation 2: 2; continuation 3: 219; rerun 1: 1 (26408827). Not admitted: 26400002 and 26399984 (replaced by
recorded reruns 26408827 and 26437703) and 26437703 itself (queued). **Coverage: 77 of 78 cells complete** (batches
0–20; query ranges tile the panel; no overlap); missing only W1 HNSW `test_ind_0.01` batches 19–20 (26437703). The
coverage check now accepts a cell whose batches are covered partly by whole-panel windows and partly by query-range
parts ending at the same panel size (C-CLI and CLI cells); before, it reported 7 such cells as inconsistent.

## Author decisions applied, 10 December 2026 (~10:00 UTC)

- **D-PG:** the single-cluster rerun continues with its fallback; the ten held S = 4 parts (26424115–26424122,
  26424126–26424127) were **released with `qrls`** (all queued). Dated protocol note committed with this record.
- **F-PG training realisations:** approved dated note written into the protocol before the F-PG analysis opens any
  data (limitation beside the split E1 and DLI-best cells; no estimator, threshold, family or gate change).
- **F-PG cross-check:** the Qdrant side runs its analyzer as a MetaCentrum job on the published input list
  (`batches` per window, `queries` ranges; rows merged by (batch, budget, query), duplicates fail).
- **26399984:** stale record left for the MetaCentrum admins.
- Kerberos: the frontend ticket from the 09:28 UTC login is not renewable (`kinit -R`: "KDC can't fulfill requested
  option"); valid until 19:27 UTC.

## F-PG complete; final input list built, 10 December 2026 (~21:00 UTC)

Monitor gap: the SSH control connection closed at about 13:45 UTC and was reopened at about 20:50 UTC; no tick ran in
between. **26437703** (rerun of the hung 26399984; W1 HNSW `test_ind_0.01` b19–20) **finished, exit 0, walltime
08:14:42**: every F-PG window is done. **Final input list** `$A10/task43-fpg-inputs-20261210/fpg_inputs.json`, SHA-256
`6c67d586eab967bd7d68cad077d5bac504b5267411abb1ca2f9ed96e793b9ce8` (builder `task43_make_inputs.py` at `7245d03`,
SHA-256 `85925f50…150d`; `SHA256SUMS` in the same directory), built on the frontend with no statistic computed:
`complete: true`; **363 windows admitted** (336 complete, 18 walltime-recovered, 9 gate-stopped before the stop);
26399984 and 26400002 listed as replaced; **78 of 78 cells covered**, 0 coverage problems; 27 entries with partial
`batches` ranges and 32 with `queries` ranges. Published in the cross-check request. The first analysis
(`tools/task43_analyze.pbs`, STUDY=fpg) needs the author's go. D-PG single-cluster rerun at ~21:00 UTC: 19 of 25
finished (exit 0), 5 S = 4 parts running, 1 queued; every multi-node part in one cluster.

## F-PG first analysis submitted, 10 December 2026 (~21:15 UTC; author's go)

Job **26446733** (`tools/task43_analyze.pbs`, STUDY=fpg; 4 CPUs, 96 GB, 12 h, zenon excluded) from stage
`task43-analysis-stage-7332781` (source `7332781`; analyzer `analyze_task43.py` `7d0057e5…b649` and job script
`8d6845a1…2c1c` unchanged since the D-PG analysis; input builder `85925f50…150d`). The job rebuilds the input list
(stops if not complete) and runs `analyze_task43.py fpg`; its rebuilt `fpg_inputs.json` must equal the published list
`6c67d586…9ce8`. Output hashes go into the cross-check request before the Qdrant side opens them.

## F-PG first analysis finished, 10 December 2026 (22:31 UTC by the frontend clock)

Job **26446733** exit 0, walltime 01:14:40, `END rc=0 2026-12-10T22:31:46Z`. Its rebuilt `fpg_inputs.json` has
SHA-256 `6c67d586…9ce8`, **equal to the published list**; output `FPG.json`
`af7b83d9942da59e64b129441a2592bc298f0056880376f62e446e07c9a5cba5`; `OUTPUT_SHA256SUMS` verified. Directory
`$A10/task43-analysis-fpg-73327810c4c0-26446733.pbs-m1.metacentrum.cz/`. The output was not opened; its hash is
published in the cross-check request before the Qdrant side opens it. The training-realisation note and its addendum
(`d944e0d`, `f558d7f`) were committed before the job started.

## F-PG cross-check: AGREED, 10 December 2026 (23:45)

Qdrant side: independent output `02112576…` (job 26446734), committed `fb62cb168` before opening `FPG.json`
`af7b83d9…`; 77 decision comparisons agree at 1e-9 with identical decisions; correlated rows equal. Record `c87a79bbf`
(Qdrant repository). Two descriptive coverage questions are open for the author (cross-check request): index-only
ratios on the correlated work rows (missing here), and correlated latency rows (reported only on the Qdrant side).

## D-PG single-cluster rerun complete; work check failed; analysis held, 11 December 2026 (02:15 UTC)

All 25 rerun parts finished, exit 0 (the last two S = 4 parts after 01:43 UTC). `tools/dpg_rerun_check.py` on the
frontend (`$A10/task43-dpg-rerun-20261211/rerun_check.json` `879efedb…ed02`): single-cluster in all 25 parts; shard
round trips 0.65–2.81 ms; work equal in 6 of 20 DLI-best parts, different in 14 DLI-best and 5 HNSW parts. S = 4
parts: farin (0–125, 125–250: equal), tyra (250–375, 500–625), elmu (375–500: equal; 875–1000), adan (625–750,
750–875); HNSW S = 4 halves on adan and elmu. Rerun input list `dpg_rerun_inputs.json` `700da7bf…955c` (complete).
Under the dated note the check failure stops the rerun before analysis; the one authorised analysis job was **not**
submitted. Author decision pending.

## Author decisions of 11 December applied; two analysis jobs submitted (11:56–12:05 UTC)

- Pushed `9156fad` (author's "push"). Dated notes committed `7c4f2d6` before any new job: D-PG fallback applied with
  the rerun as descriptive sensitivity; F-PG correlated descriptive rows completed; A15-PG/A16-PG frozen.
- Analyzer `6810402` (`analyze_task43.py` `cee4ef08…`): `dpg-rerun` study (same estimator; decisions replaced by
  "descriptive"); F-PG correlated rows gain the index-only ratio and 4 latency rows. Existing analyzer tests 6/6 OK.
- Stage `task43-analysis-stage-6810402` (builder `c1df0046…`, job script `8d6845a1…` unchanged). **26457242**
  STUDY=dpg-rerun (the one authorised D-PG analysis job; same script and resources as 26415851); **26457243**
  STUDY=fpg (rerun of the F-PG analysis on the published list for the 9 added descriptive rows). Each rebuilds its
  input list, which must equal the published one (`700da7bf…955c`, `6c67d586…9ce8`).

## D-PG rerun descriptive analysis finished, 11 December 2026 (18:10 UTC)

Job **26457242** exit 0, walltime 00:04:43; rebuilt input list equal to the published rerun list (`700da7bf…955c`);
output `DPG-RERUN.json` `41beee07d47c444ea936bc95b94e2f8da21f080cf8384160beef093a50c2efae`, `OUTPUT_SHA256SUMS`
verified; hash published in the cross-check request before the Qdrant side opens it. 26457243 (F-PG + 9 rows) running.

## F-PG analysis with the 9 descriptive rows finished, 11 December 2026 (19:14 UTC)

Job **26457243** exit 0, walltime 01:06:14; rebuilt list equal to the published one (`6c67d586…9ce8`); output
`FPG.json` `4bce38a6651d18e72748f91062210c2c2f1dcfca58e6261a295fd0d534aa1664`, `OUTPUT_SHA256SUMS` verified. Own-output
consistency check against `af7b83d9…`: 77/77 decision comparisons identical; correlated work rows unchanged plus
`index_only`; 4 correlated latency rows added; `per_arm` identical. Hash published for the Qdrant re-check.

## A15-PG and A16-PG submitted, 12 December 2026 (~04:00 UTC; author: "submit the jobs when the rehearsals pass")

All local rehearsals passed (A15-PG: every trial of every arm; A16-PG: replica and PITR for DLI-best and CLI;
`docs/research/engineering/A15_PG_RESULTS.md`, `A16_PG_RESULTS.md`). Stage `$A10/a15a16-stage-adaf59b` (source
`adaf59b`; runtime `48b51ab1…`, trainer `01989fc1…`, container and `binaries.sha256` linked from
`fpg-primary-74f4330`; `inputs.sha256` verified). 20 jobs, each 8 CPUs, 96 GB, 100 GB SSD, 24 h, AMD, zenon excluded;
list `$A10/a15a16-submissions.tsv`, logs `$A10/a15a16-logs/`:

| Arm | A15-PG insert+delete+vacuum | A15-PG publication+checkpoint | A16-PG replica | A16-PG PITR + dump |
|---|---|---|---|---|
| E1 | 26472780 | 26472781 | 26472782 | 26472783 |
| DLI-best | 26472784 | 26472785 | 26472786 | 26472787 |
| CLI | 26472788 | 26472789 | 26472790 | 26472791 |
| C-CLI | 26472792 | 26472793 | 26472794 | 26472795 |
| HNSW | 26472796 | 26472797 | 26472798 | 26472799 |

A15-PG: 1M W2 plan, base batch 18, seeds 20261215 + arm index, 8 trials per kill point. A16-PG: 1M W1 plan, knobs
E1 28,000, DLI-best 20,000, CLI 20,000, C-CLI 7,000, HNSW ef 30; PITR target after batch 10. Any failed A15-PG trial
stops its arm and goes to the author.

## A15-PG: first trial failed in the driver's completion step; queued A15-PG jobs held, 12 December 2026 (03:45 UTC)

**26472780** (E1, insert/delete/VACUUM) prepared its base at batch 18 and stopped at **insert trial 0** (exit 1), per
the frozen pass rule. The trial record: SIGKILL 0.158 s into a COPY (classification "killed, not proven": no xid, no
WAL yet); recovered; **after-crash checks all passed** (live set = heap, 1,000/1,000 exhaustive answers equal brute
force, census complete). The failure came after: the driver's completion of the interrupted batch failed the
controller's gate ("committed heap membership differs from the frozen plan"). **Cause: a driver bug, not a recovery
defect.** The 1M W2 plan deletes, in the same batch, about 14,000 of the 45,000 rows that batch inserts (batch 19:
13,891); after a crash those rows are missing from the heap, and the completion re-inserted them but left them out of
its delete list. The rehearsal fixture never deleted same-batch inserts. **Fix** (local): the completion deletes the
batch's deletes that are in the heap or about to be inserted; the fixture gains `--same-batch-delete`; reproduced and
checked locally (old driver fails, fixed driver passes: see below). **Held** (`qhold`, reversible): the 8 queued A15-PG
jobs 26472784–85, 26472788–89, 26472792–93, 26472796–97. 26472781 (E1 publication/checkpoint) was already running
and has the same driver. A16-PG jobs do not use the completion and continue. **Author decision:** resubmit A15-PG
from a fixed stage (recorded reruns), per the frozen rule that a failed trial goes to the author.
- **12 December, ~06:00 UTC — A15-PG driver bug reproduced and fixed locally.** Fixture
  `tools/make_a15pg_fixture.py --rows 100000 --delete-fraction 0.2 --same-batch-delete 0.31` (each later batch also
  deletes the last 31% of the rows it inserts, as the 1M W2 plan deletes ~31% of a batch's own inserts). The submitted
  driver (`adaf59b`, run from its own source tree) fails on **trial 0 already, with no kill**: the rows a batch inserted
  and deleted itself are absent from the heap, the completion treated them as missing and re-inserted them, and the
  gate rejected the result ("committed heap membership differs from the frozen plan"). So every trial whose batch got
  past its deletes fails, crash or not; this is exactly the 1M failure. (A first local attempt appeared not to
  reproduce it: `python -m` imported the fixed module from the working directory; rerun from the old tree.) **Fix:**
  the completion moves the heap to the plan's live set after the batch: insert what the batch leaves live and the heap
  lacks; delete what the batch deletes and the heap still holds. Fixed driver on the same fixture: insert 8/8 and
  delete 8/8 trials pass (14 proven mid-statement, 2 not reached), with completion counts 0/0 where the batch had
  finished and 3,800–13,800 inserts plus 20,000 deletes where it was interrupted.

## A15-PG resubmitted as recorded reruns, 12 December 2026 (author: "yes")

Stage `$A10/a15-stage-9757c1a` (source `9757c1a`, containing the completion fix `5af8537`, checked in `source.tar`;
runtime, trainer, container and `binaries.sha256` linked from `fpg-primary-74f4330`; `inputs.sha256` verified). The 8
held jobs (26472784–85, 26472788–89, 26472792–93, 26472796–97) were deleted; the two E1 jobs 26472780 and 26472781
had failed (exit 1) on the driver bug. **Reruns** (same frozen settings: 1M W2, base batch 18, seeds 20261215 + arm
index, 8 CPUs, 96 GB, 24 h, zenon excluded; list `$A10/a15-rerun1-submissions.tsv`):

| Arm | insert+delete+vacuum | publication+checkpoint | replaces |
|---|---|---|---|
| E1 | 26476056 | 26476057 | 26472780, 26472781 (failed) |
| DLI-best | 26476058 | 26476059 | 26472784, 26472785 (held, deleted) |
| CLI | 26476060 | 26476061 | 26472788, 26472789 |
| C-CLI | 26476062 | 26476063 | 26472792, 26472793 |
| HNSW | 26476064 | 26476065 | 26472796, 26472797 |

The A16-PG jobs 26472782–83, 26472786–87, 26472790–91, 26472794–95, 26472798–99 continue unchanged.
- **12 December, 09:45 UTC — first A16-PG results at 1M (5 of 10 jobs, exit 0, all PASS):** replica E1 26472782,
  DLI-best 26472786, CLI 26472790: 0 replay inconsistencies under `wal_consistency_checking = 'all'`, 1,000/1,000
  test-panel answers equal on the hot standby, every index page identical (WAL 28.9, 28.5, 15.9 GB); PITR E1 26472783,
  DLI-best 26472787: restored to the LSN after batch 10, 1,000/1,000 answers equal, 550,000 rows. Remaining A16-PG
  jobs running; A15-PG reruns 26476056–65 queued.
- **12 December, 15:45 UTC — A16-PG complete: 10/10 passed** (results `docs/research/engineering/A16_PG_RESULTS.md`).
  A15-PG: E1 and DLI-best complete (4 jobs, 80/80 trials passed), CLI publication+checkpoint 26476061 passed
  (publication 8, checkpoint 8 proven); CLI, C-CLI and HNSW jobs running.

## Storage quota exceeded on budejovice1, 12 December 2026 (~17:15 UTC)

A15-PG jobs **26476060** (CLI insert/delete/VACUUM) and **26476063** (C-CLI publication/checkpoint) ended with exit 1
on `OSError: [Errno 122] Disk quota exceeded` while writing their final `classification.json`. **Both had completed
every trial first** (`trials.jsonl` intact): 26476060 24/24 passed (insert 6 proven, 2 not proven; delete 8; vacuum
8), 26476063 16/16 passed (publication 8 not reached; checkpoint 8 proven). The classification is recomputable from
`trials.jsonl`; no trial is lost. A write probe at 17:19 UTC on `$A10` failed with the same error: the account's
storage quota (recorded on 4 December as 3.22 TB) is exhausted. Qdrant's A13 jobs are in state H (held). Three
A15-PG jobs (26476062 C-CLI insert/delete/vacuum, 26476064–65 HNSW) are still running and will fail at their next
write. Nothing was deleted (only data owned by this account; the A13 states belong to the Qdrant study). Decision
for the author: request a quota increase from MetaCentrum, or free space.
- **12 December, ~19:05 UTC — storage measurement (author's authorisation via the Qdrant side).** The Qdrant session
  deletes `a13-20261204/state/C-CLI.tmp-26467298…` and `conda-pkgs/` (author authorised); `envs/` is kept (shared
  `py312-torch251`). Job **26483046** (1 CPU, 1 GB, 1 h 30 min, zenon excluded) runs `du -s` per top-level directory,
  per `a13-20261204` entry and state, and per `a10-20261202` entry (grouped by prefix); it deletes nothing, writes on
  node scratch and copies only the report to the home storage (`/storage/brno2/home/nico/du-report-20261212/`), since
  budejovice1 refuses writes. Own jobs write as little as possible until space is freed. **Source of "3.22 TB":** not
  measured here; it is the value the Qdrant manifest recorded on 4 December (`a13/PBS_MANIFEST.json`, `quota_check`:
  "budejovice1 quota 3.22 TB, used 616 GB; files 447k of 1M"), whose command is not stated there. What this side
  measured: writes to budejovice1 fail with EDQUOT (errno 122) since about 17:15 UTC; `quota` on the frontend lists
  only the local `/dev/sda2`, not the NFS storage.
- **12 December, 18:45 UTC — storage writable again** (the Qdrant side deleted the C-CLI temporary state and
  `conda-pkgs`, author authorised). `run/classification.json` regenerated from the complete `trials.jsonl` for
  26476060 and 26476063 (marker `classification.REGENERATED.txt` beside it; the jobs' `SHA256SUMS` predate both files).
  The three A15-PG jobs that were running (26476062, 26476064–65) continued. Measuring job 26483046 running.
- **12 December, ~20:35 UTC — storage measurement rerun.** 26483046 was cut at its 1 h 30 min walltime (exit -29)
  without numbers: `du` over NFS was slower than planned, and its sorted output was written only at the end. Recorded
  rerun **26483543** (as instructed): 8 h, 4 GB, 1 CPU, zenon excluded; one line per directory appended and flushed
  as soon as measured (`du-report-r1.txt` in the home storage), largest folders first (A13 states, A13 data, a10,
  qdrant-sisap23-*, development-*, final-benchmark, dli-emma-path, dli-v120, postgresql-*), then the rest.
  Read-only: deletes nothing.
- **12 December, ~19:45 UTC — A15-PG 26476062** (C-CLI insert/delete/VACUUM) finished, exit 0, PASS, 24 trials
  (insert 7 proven, 1 not proven; delete 8 proven; VACUUM 8 proven). All non-HNSW A15-PG jobs are now complete and
  passing (8 jobs, 160 trials). HNSW 26476064/65 still running (partial by the dated note).
- **12 December, ~21:10 UTC — A15-PG HNSW profiling (dated note).** The slowness is pgvector's HNSW VACUUM, not the
  test code. Local 200k-row fixture: one VACUUM (50,000 dead rows) ran > 50 min and was cut by the rehearsal timeout.
  On the cluster (1M, W2): 26476065 on eluo1-2 has one VACUUM running 7 h 37 min (one parallel worker at 100%, zero
  trials recorded); 26476064 on eluo1-1 took 3.7 h for its first trial and its current VACUUM is at 27 min. Every
  trial runs at least one VACUUM (completing the interrupted batch); the dated note adds the batch's VACUUM.
  Driver changes committed (`a15pg.py`); E1 one-trial rehearsal passed with phase timings recorded. The HNSW rerun
  is not submitted: its sizing goes to the author.
- **12 December, 20:13 UTC — storage measurement (26483543, partial, `du -s`, GiB).** A13 states: HNSW 96.0, E1 80.1,
  DLI-best 80.1, CLI 44.6, C-CLI 44.6; A13 data 146.1; a10-20261202 121.3; dli-emma-path 95.1;
  postgresql-cli-replication 81.7; a9 38.7; postgresql-native-temporal-dli 34.3; final-benchmark 18.8;
  development-search-timeout 16.2; cli-20261128 7.5; dli-v120 1.4; envs 1.2; everything else < 1 each
  (qdrant-sisap23-* and the other development-* folders together ~0.6). Sum so far **~0.91 TB** (remaining A13
  entries still being measured), far below the 3.22 TB recorded on 4 December, so the EDQUOT is probably the
  **file-count** quota (recorded then as 447k of 1M files) or a lower block quota; not yet determined.
- **12 December, 20:16 UTC — storage measurement complete** (26483543, exit 0, 46 min). Remaining A13 entries:
  `plans` 0.39 GiB, `runs` 0.56 GiB, others negligible. **Total of the account root: 1.167 TiB** (sum of the
  per-entry `du -s` lines; report `du-report-r1.txt` on the home storage). The EDQUOT at ~17:15 UTC is therefore
  not explained by a 3.22 TB block quota; the file-count quota (or a lower block quota) remains the candidate.
- **13 December, 00:43–10:16 UTC — Kerberos ticket expired**; no monitoring possible (jobs unaffected). At 10:16 UTC:
  HNSW 26476064 at 22.9 h with 5 trials (insert: 4 proven, 1 not proven; all passed); 26476065 at 22.9 h with 1
  trial (publication 0 "not reached", passed; publication is "not applicable" for HNSW by the 12 December note). Both
  will be cut at 24 h; their trials are partial, not the result.
- **13 December, ~10:45 UTC — A15-PG HNSW profiling job 26491170** (author's decision): stage `a15-stage-e09708a`
  (source e09708a: driver 4cf2da4 + `A15_PROFILE` mode; runtime, trainer and image hard-linked from the sealed stage,
  hashes unchanged), HNSW, kill point insert, one trial, `log_min_duration_statement=1000`; output dir marked
  `-profile`; listed in `a15-profile-submissions.tsv`. Profiling only, not a result. Dated note of 13 December added
  to the protocol (rerun as frozen; analysis of the allowed VACUUM variant).
- **13 December, ~11:20 UTC — HNSW 26476064 and 26476065 cut at 24 h** (exit -29), as decided. **Partial, not the
  result** (author's decision of 13 December): 26476064 5 trials (insert: 4 mid-statement proven, 1 killed not
  proven; all passed); 26476065 1 trial (publication 0 "not reached", passed; publication is not applicable for
  HNSW). Their `trials.jsonl` stay as evidence; the frozen HNSW rerun supplies the result.
- **13 December, 12:15 UTC — profiling job 26491170, observation during prepare.** `prepare` replays batches 0–18
  through the same controller, so under the 12 December note the HNSW base is now built with the batch's VACUUM after
  every batch, as the DLI arms' controller always did. Prepare batches take ~520–550 s on eluo1-3 (vs ~200 s without
  VACUUM in 26476064/65), i.e. one HNSW VACUUM over one batch's deletes costs roughly 5–6 min. **Hypothesis, to be
  checked by the profile (not a finding):** the 3.7 h trials of 26476064/65 came from the first VACUUM after the crash
  having to clean the deletes of all 18 base batches at once (their base had never been vacuumed); with the base built
  as now, a trial's VACUUMs cover one batch each.
- **13 December, 13:45 UTC — profiling job 26491170 finished** (exit 0, 3.0 h; prepare 2.8 h at ~530–560 s per batch
  on eluo1-3). One HNSW insert trial, killed, not proven, passed (profiling only, not a result). Phases: restore 0.4 s,
  batch to kill 0.4 s, checks after crash 33 s (vectorised recall), completion + next batch 984 s, checks after
  maintenance 27 s; total ≈ 17 min. Server log (statements ≥ 1 s): each HNSW `VACUUM (INDEX_CLEANUP ON)` 319–378 s,
  each batch COPY 118–185 s. **The 12 December hypothesis holds:** with the base vacuumed after every batch, a trial's
  VACUUMs cover one batch each; the 3.7 h trials of 26476064/65 came from a never-vacuumed 18-batch base. The recall
  check was never the bottleneck.
- **13 December, 13:50 UTC — frozen HNSW rerun submitted** (author's decision of 13 December), in parallel, from
  `a15-stage-e09708a` (inputs re-checked): **26494423** `insert+delete+vacuum` (estimate 9 h trials + 2.8 h prepare;
  ×1.5 = 17.7 h ≤ 22 h) and **26494424** `publication+checkpoint` (publication recorded "not applicable"; estimate
  4 h + 2.8 h; ×1.5 = 10.2 h). 8 trials per applicable point, seed 20261219 (unchanged), no VACUUM dropped (the
  variant in the 13 December note is not used). Listed in `a15-hnsw-rerun-submissions.tsv`.
- **13 December, ~15:30 UTC — F-PG W2 control VACUUM sensitivity prepared (not submitted).** Code `bc0843b`
  (`CONTROL_VACUUM` switch; default path unchanged), dated note `b9b7f5b`. Local rehearsal on the small F-PG fixture
  (W2, HNSW + IVFFlat): with the switch, driver complete and a VACUUM after each batch with deletes (HNSW 5.3/5.5 s,
  IVFFlat 0.0 s); without it, driver complete and no VACUUM record. Stage `fpg-sens-vacuum-b9b7f5b`: released runtime,
  trainer, image and config generator hard-linked from `fpg-primary-74f4330` (hashes unchanged); only `source.tar`,
  `source_commit.txt` and the job script are new (the control path differs from 74f4330 only by the switch). Window
  plan `$A10/fpg-sens-vacuum-plan.json`: 33 jobs, ≈ 369 node-h estimated from the released per-batch times plus a
  VACUUM allowance (HNSW 360 s, IVFFlat 120 s per batch), every window ≤ 22 h by the 1.5 rule. Waiting for the
  submission go-ahead.
- **13 December, ~14:20 UTC — F-PG W2 control sensitivity submitted** (user's "submit"): 33 jobs 26494942–26494975
  from `fpg-sens-vacuum-b9b7f5b` (inputs re-checked), `CONTROL_VACUUM=1`, walltimes per window from the plan (6–22 h),
  8 CPUs, 96 GB, 100 GB SSD scratch, AMD, zenon excluded; logs in `$A10/fpg-sens-logs/`; list
  `$A10/fpg-sens-vacuum-submissions.tsv`. Descriptive only (dated note `b9b7f5b`).
- **13 December, 16:15 UTC — first F-PG W2 control sensitivity windows finished**, exit 0, driver complete, a
  VACUUM record for each of the 20 batches with deletes: IVFFlat test_ind_0.03 b20 (0.3 h), test_ind_0.1 b19–20
  (0.3 h), test_ind_0.3 b19–20 (0.5 h). Planned from the released runs' times at 3.4–3.8 h each, so these windows ran
  about 8–12× faster in wall time (prefix replay included). Job wall time only; not an analysed result.

## 13 December 2026, approximately 17:54 UTC — PostgreSQL handoff

Author confirmed previous monitor stopped. Read-only PBS checks against the 33-row sensitivity ledger and
26494423/24 showed nine exit 0 and 26 running across both studies. A subsequent filesystem check found ten
driver markers (including 26494960 and 26494964), each with control cleanup count equal to its inclusive
last batch. Reconcile PBS at next check. No sensitivity FAILED.json observed. Both A15 logs had passing
trial lines and no STOP. A rollback warning in 26494423 requires final log review. No terminal PASS claimed.
No submission, recovery or release. Local analyzer dbb355b passed synthetic CLI parity against the released
estimator for all 20 rows. Production hashes and independent agreement remain pending.

## 13 December 2026, 18:00 UTC — A9-PG validation wave

Author authorized all seven validation jobs. Dataset and validation freeze ec9690b,
source aa774c990313e5ffbcde7ca5a08c64b8861341cf, stage $A10/a9pg-check-aa774c9.
Local and staged source.tar SHA-256 e88b1df7ced209474cc1a173db8fdc5d74ee7d7cfd28089f7efa8cd4291602bf.
Verified inputs.sha256 before submission, runtime 26336463. Local disposable PostgreSQL
18.6 halfvec checks passed at 640/768/1024 cosine, 1024 Euclidean and 128 inner product.
Synthetic 21-snapshot replay passed and rejected the injected digest mismatch.

Each request is one AMD node excluding zenon, 8 CPUs, 96 GB, 100 GB SSD scratch, 1 h.
All seven queued at first check. Ledger $A10/a9pg-check-aa774c9-submissions.tsv,
logs $A10/a9pg-check-logs-aa774c9, output $A10/a9pg-check-<dataset>-<job>.

| PBS job | Dataset |
|---|---|
| 26497913 | imagenet-align-640-normalized |
| 26497914 | arxiv-nomic-768-normalized |
| 26497915 | landmark-nomic-768-normalized |
| 26497916 | coco-nomic-768-normalized |
| 26497917 | dreams |
| 26497918 | agnews-mxbai-1024-euclidean |
| 26497919 | llama-128-ip |

Validation only. Require exit 0, PASS in check.json and verified SHA256SUMS.
AG News and llama primary work remains pending a separate native build decision.

## 13 December 2026, 18:21 UTC — integrity checkpoint and proposed parallel waves

A9-PG 26497913–19 all finished exit 0 in 33, 44, 31, 32, 30, 50 and 30 s
respectively. All seven check.json files report PASS for 42 snapshots each.
Verified SHA256SUMS in every output. AG News and llama remain pending a new native
build decision, including controls. No benchmark admission from these checks.

A15 26494423 running with passing insert and first delete lines, no STOP. 26494424
exit 0, 03:53:40, PASS and verified hashes. Ledger has eight proven checkpoints and
one N/A publication marker. Terminal message incorrectly reports 16 trials. Future
summary code counts applicable records. Original logs unchanged. Learned runs
26476056–63 checked against trials.jsonl, all 160 attempts passed. C-CLI publication
unreached 8/8. See the [interim report](../engineering/A15_PG_RESULTS.md).

Sensitivity 12 exit 0 (26494956, 58, 60, 62, 64, 65, 66, 68, 69, 71, 73, 75),
21 running, no FAILED.json observed. Verified runtime and batch file hashes for
the 12 completed markers. Each evaluation window and every cleanup batch through
its endpoint matched. Full row-level admission and output hashes pending.
No retries, submissions or adjustments. Prior status entries remain historical.

Prepared two read-only stages in $A10. All source archives matched locally and
remotely, inputs.sha256 verified. Runtime 26336463 unchanged.
- pg-feasibility-87fce45, source 87fce45afaca25b029dc256af44d3591503a1f67,
  inputs.sha256 digest f1da6b868431066074a6682be215564bfe90023e30f47f71e297078abf3afc51.
- pg-static-6dddc24, source 6dddc24f7d501f871c862de867207aa29e86f8ad,
  inputs.sha256 digest fefaa72e89586323fcc318f23cfcebead387c516fd007808ba58fb834bb4b6ad.

[Proposed waves](PG_FEASIBILITY_2026-12-13.md). Local sealed rehearsal passed
two-server CLI/C-CLI, changing queries and delete streams. Full pilot grids on
synthetic data passed CLI, IVFFlat, HNSW, DLI-best, C-CLI and E1. Static 16-list
fixtures passed 640, 768 and 1024 dimensions including two rebuilds. No cluster
submission authorized here. Filesystem capacity is not account quota. RPC quota
service unreachable. SSH connected and ticket expiry 20:16 UTC.

## 13 December 2026, 18:34 UTC — author freeze and feasibility authorization

Author froze [A12-PG](A12_PG_FREEZE_CANDIDATE.md) including the separately labelled
D-PG harness proxy and [matched cleanup costs](fpg/FPG_MATCHED_COST_PROPOSAL_2026-12-13.md)
as descriptive. Approved the 71 feasibility jobs (38.5 estimated, 150 requested node-hours).
Reverified both sealed stage hashes. Expand each independent wave after its representative
passes. No primary jobs approved. Concurrency target deferred pending the author's A13
versus PostgreSQL priority decision. Before primary submissions obtain actual file-count
quota evidence from a small read-only job and Qdrant-side independent analysis capacity
agreement via the author. Neither gate is satisfied by available filesystem space.

### 13 December 2026, 18:35–18:37 UTC — first authorized dispatch

Ledger $A10/pg-feasibility-20261213/submissions.tsv. Each pilot uses the settings of
PG_FEASIBILITY_2026-12-13.md. PBS accepted the following representatives.

| PBS job | Stage | Scope |
|---|---|---|
| 26498716 | pg-feasibility-87fce45 | A14.3 CLI gate, S=2, adan, scatter grouped by cluster, 3 h |
| 26498718 | pg-feasibility-87fce45 | W3-20261201 DLI-best, 2 h |
| 26498720 | pg-feasibility-87fce45 | arxiv-nomic-768-normalized W2 DLI-best, 2 h |
| 26498721 | pg-static-6dddc24 | synthetic static 768, 2 h |

Separate read-only pre-primary quota check 26498896, pg-quota-7e9a297, one AMD node,
8 CPUs, 96 GB, zenon excluded, 5 minutes. Check the source timestamp in quota.out.
Login cache at 18:30 UTC reported 970,501 of 1,000,000 files used. Request for
independent analysis capacity passed to author for relay, no agreement assumed.

### 13 December 2026, 18:55 UTC — file-count quota check (26498896)

Job 26498896 (eluo1-1, exit 0, input checks OK). NFS quota RPC unavailable from the node; MetaCentrum's
`quota.csv` as of 18:30:02 UTC: **970,501 of 1,000,000 files used on budejovice1, 29,499 free** (shared with
Qdrant's campaign). The planned primary execution adds about 12,650 files plus pilots: the margin is thin, and
primary submissions stay held until the author decides on file headroom.

### 13 December 2026, 19:00 UTC — feasibility outputs moved to brno2; three representatives verified

Account quotas from MetaCentrum's login cache (`/var/cache/motd.users`, 18:45 UTC): budejovice1 1.24 TB used
(soft 3.22 TB, hard 5.37 TB; the 3.22 TB recorded on 4 December is this soft block quota) and **970,521 files
(soft 1,000,000, hard 1,100,000)**; brno2 0.18 TB used (4.29 TB) and 346,672 files (soft 2,500,000). On the user's
instruction, expansion jobs write outputs and logs to brno2
`/storage/brno2/home/nico/lmi-metacentrum/pg-feasibility-out-20261213/` (inputs stay on budejovice1, read-only; the
ledger stays in `$A10/pg-feasibility-20261213/`). Dispatcher change committed here; Codex's deployed original kept
in `dispatch/v1-codex/`. Dry tick at 18:56 UTC: representatives 26498718 (W3-20261201 DLI-best), 26498720
(arxiv W2 DLI-best) and 26498721 (static 768) **verified PASS** by `pg_feasibility_check.py`; 26498716 (A14.3 CLI
gate) running. Expansion of the three passed waves (66 jobs, within the 71 authorised) follows.
- **19:05 UTC — expansion dispatched** by `pg_feasibility_wave.py --dispatch` (stage pins and `inputs.sha256`
  re-checked): 66 jobs (W3–W5 streams 15, A9 cosine 49, static 2), PBS ids 26500540-26500605, all in the ledger (70 lines
  incl. the 4 representatives); outputs and logs on brno2. The A14.3 C-CLI gate (the 71st) waits for the CLI
  representative 26498716.
- **~20:15 UTC — A14.3 CLI gate representative 26498716 verified PASS** (parity, reference and distributed gates,
  both nodes on the same CPU model, AMD EPYC 9554, adan). C-CLI gate **26500727** dispatched: the 71st and last
  authorised feasibility job (ledger 71 lines). Expansion jobs so far: 7 finished exit 0, 59 queued.
- **20:50 UTC — 66 of 67 expansion jobs finished (exit 0) and all 66 verified PASS** by `pg_feasibility_check.py`
  run over every output on brno2 (W3–W5 streams 15, A9 cosine 49, static 2; checksums, pilot scope, gates, batches,
  cleanup evidence where applicable). Remaining: C-CLI gate 26500727 queued. No test panel was evaluated.

### 13 December 2026, 21:26 UTC — A12-PG analysis

The author approved one A12-PG analysis and one F-PG sensitivity plus matched-cost
analysis after all windows pass. No retries or primary submissions. A12-PG job
26503971 queued from brno2 pg-analysis-stage-211a564, inputs.sha256 digest
`1e11beacecb4280da9db5a2e28a7a6272ae1778e529e8ab9a96b927d00b28f4d`.
One AMD node excluding zenon, 8 CPUs, 96 GB, 10 GB SSD, 12 h.
Destination brno2 pg-analysis-a12-$PBS_JOBID. Independent agreement pending.

### 13 December 2026, 21:29 UTC — sensitivity stage

32 finished with PBS exit 0, 26494953 running. No control failure marker.
Sealed brno2 pg-analysis-stage-08042c3, inputs.sha256 digest
`5f90ee6deebde157f90f871ec757ed17f2ca9e5d6deb42cc9f0b951c1b69600f`.
One-shot local watch checks all 33 terminal exits, completion and failure markers
and stage hashes before the authorized analysis. The brno2 submission directory
guards against duplicate submission. Check its receipt before any intervention.

### 13 December 2026, 21:49 UTC — capacity and placement

Author relayed conditional independent capacity through 10 January for matched cleanup,
A12 including separately labelled proxy, A14.3, W3–W5 and five cosine A9 datasets.
No primary authorization. Stopped the local waiting process before dispatch, verified
no sensitivity submission, and restarted the same single-use watch with exclusions.
PBS confirmed queued A12 26503971 amended in place with cl_halmir=False and
cl_turin=False. No change to CPU, memory, walltime, stage or analysis. C-CLI
26500727 already requires adan. No job cancelled or resubmitted.

### 13 December 2026, 21:56 UTC — author placement and storage correction

PBS confirmed 26500727 still queued, adan scatter:group=cluster retained, explicit
cl_halmir=False and cl_turin=False added in place alongside cl_zenon=False.
26503971 already has all three. Existing running 26494423 and 26494953 on elmu1
and deimos respectively were left intact. No new submission or rerun. Future
PostgreSQL requests must include all three flags even when pinning a cluster or
overriding select. Never edit sealed stages in place.

Primary outputs and logs go to plzen1, with vestec1-elixir as alternative.
The 21:45 UTC personal quota cache showed 3221.225472 GB / 3000000 files soft
and 2147.483648 GB / 2000000 files soft respectively. Both reported five files,
byte usage shown as a dash. Both home directories passed a read-only writability
check. Recheck the account line and EDQUOT before each group. Existing analysis
and feasibility output stays in place. PostgreSQL independent checks take
priority if A13 continues into January. The M-PG used-footprint study is draft only.

### 13 December 2026, 22:05 UTC — M-PG used-footprint sensitivity

Author froze 9c9e778 and authorized four jobs. Freeze 907061f pushed before
submission. Stage $A10/mpg-bdiag-46e1008, inputs.sha256
`af6048eb83d3caed299a267920f078d1e9ab5382638fa9f8d56bae702702fff0`
verified, sealed runtime 26336463. Original build manifest pins and released
input digest verified. plzen1 personal quota showed 5 files of 3M, dash for
usage, 3221.225472 GB limit. Checked all five entries by direct listing
(only one 22-byte file plus directories) and verified a stage digest copy.
Output, receipts and submissions.tsv under plzen1 lmi-metacentrum/mpg-used-20261213.
One elmu1 AMD node each, all three exclusions, 8 CPUs, 100 GB scratch, 4 h.
PBS confirmed all four queued with exact memory requests. No primary submissions.

| Job | Arm | Snapshot | Knob | Fraction of U | MiB |
|---|---|---|---:|---|---:|
| 26505456 | E1 | 26375533 | 28000 | ½ | 1999 |
| 26505457 | DLI-best | 26375534 | 20000 | ½ | 1999 |
| 26505459 | E1 | 26375533 | 28000 | ¼ | 1201 |
| 26505460 | DLI-best | 26375534 | 20000 | ¼ | 1201 |

### 13 December 2026, 22:16 UTC — local primary rehearsals

The first synthetic fixture used an unapproved 64-dimensional shape and the
dimension guard stopped E1, DLI-best, HNSW, IVF, CLI and C-CLI before evaluation.
Both static paths passed. Recorded replacement using approved dimension 640,
100 deletes per update, changing queries and replay through batch 1 passed all
eight paths on the sealed runtime with miniature grids. No PBS jobs.
The subsequent 10000-list IVF rehearsal stopped at CREATE INDEX before any
query. Required 627 MB exceeded maintenance_work_mem 64 MB. Original stderr
digest 0130741b8cf602be0f8aee656c974b7c33a24a29cad0cbba2abc7da45a266eb4.
The author approved a separate local rehearsal with SET LOCAL maintenance_work_mem
2 GiB scoped to the build transaction. No primary admission implied.

### 13 December 2026, 22:20 UTC — primary protocol freeze before dispatch

Author approved the 100-node primary campaign, including descriptive native
HNSW alone for AG News and llama. See primary/FREEZE_2026-12-13.md, the
referenced exchange fields and the pinned windows list. The authorized local
IVF replacement passed all 15 settings including exhaustion, after deletion,
with 2 GiB build-only memory and verified reset. No setting or family chosen
from primary observations. CLI feasibility 26498716 reverified on adan EPYC
9554. C-CLI distributed work waits on 26500727. No primary job submitted yet.

### 2026-12-13T22:21:49.503868+00:00 — F-PG matched sensitivity analysis

Authorized analysis job 26505586.pbs-m1.metacentrum.cz submitted after all 33 clean exits and markers. Stage 08042c3 on brno2, one AMD node excluding zenon, 8 CPUs, 96 GB, 10 GB SSD, 12 h. Outputs on brno2. No retry or release.

### 13 December 2026, 22:23 UTC — primary dispatch started (Codex); continued by Claude from 22:35 UTC

Frozen protocols `84563d1`; stage `$A10/pg-primary-84563d1` (inputs pin `8b5b6153…`); approval
`$A10/pg-primary-dispatch-20261213/approval-v1.json` (sha256 `c6b9fbe8…`, plan `windows.json` `e57bc512…`, 588 windows,
about 6,224 node-h); dispatcher `dispatch_v2.py` (= `tools/pg_primary_dispatch.py` at this commit, sha256
`e248752d…`; the earlier `qstat -F json` call replaced by a text parser). The per-study ledgers (`*.jsonl`) and the
dispatcher's own manifest log live in the dispatch directory; outputs on plzen1
`lmi-metacentrum/pg-primary-20261214/`. At 22:35 UTC: 23 windows submitted (26505570–81, 26505591–601), every
reservation with a PBS receipt, none ambiguous. Codex stopped at its usage limit; Claude continues the same ticks.

### 14 December 2026, 08:50 UTC — gate windows processed; 100 primary windows submitted

Overnight no tick ran (the monitoring session restarted), so the 23 gate windows were processed at 08:49 UTC by
`dispatch_v2.py` (approval-v1 unchanged). **18 passed** verification. **3 failed, all IVFFlat** (w3 ids, w4, w5;
26505579–81): `ProgramLimitExceeded('memory required is 4993 MB, maintenance_work_mem is 2048 MB')` at CREATE INDEX
of the 10,000-list index at 1M, before any query; the frozen 2 GiB build-only setting came from the small synthetic
rehearsal. **2 cut at walltime** (−29): A14.3 CLI S=1 gate 26505570 (4 h) and A9 AG News HNSW gate 26505577 (3 h).
The dispatcher blocks those arms; nothing was resubmitted. Then 8 ticks submitted **100 windows** (A9 98, W4 1,
W5 1) up to the 100-node limit, outputs on plzen1. Also: C-CLI feasibility gate 26500727 **verified PASS** (adan,
AMD EPYC 9554); A15-PG HNSW 26494423 **PASS** (24 trials: insert 7 proven + 1 not proven, delete 8, VACUUM 8);
analysis jobs 26503971 (A12-PG) and 26505586 (F-PG sensitivity) exit 0; M-PG sensitivity 26505456–60 exit 0.
**Author decisions needed:** IVFFlat build memory (protocol amendment); resume of the two cut gates (approval
`resume`); admitting A14.3 C-CLI (new approval version).

### 14 December 2026, 09:30 UTC — amendment fb7d604, stage and approval-v2 deployed

Author approved the amendment (`primary/AMENDMENT_2026-12-14.md`, commit `fb7d604`): IVFFlat build-only memory 8GB;
measured re-plan of A9 HNSW (×2.5) and A14.3 CLI/C-CLI (×2.2); A14.3 C-CLI admitted; dispatcher replaces
approval-named failed windows and skips superseded ids. Plan v2 `windows.json` `c3e2d822…` (650 windows, about
7,467 node-h; v1 kept as `windows-v1.json`; every unaffected window id unchanged). Stage `$A10/pg-primary-fb7d604`
(inputs pin `afe3474a…`; only `source.tar`, `source_commit.txt`, `windows.json` new, every other file hard-linked
and hash-identical to `pg-primary-84563d1`). Approval `approval-v2.json` (pin `c3658e7e…`): resume of the 3 failed
IVFFlat gates (26505579–81), superseded ids the two cut gates (26505570, 26505577). Deployed as `dispatch_v3.py` +
new `pg_primary_plan.py` (v1 files kept read-only). First v2 ticks: nothing submitted, because the 100 windows
already queued fill the 100-node cap; the replacement and new gates go first as nodes free.
- **14 December, ~09:45 UTC — node cap 106 (author).** The 100 queued windows filled the 100-node cap, holding back
  the six gate windows that unblock IVFFlat W3–W5, A9 HNSW and A14.3 CLI/C-CLI. The author raised the dispatcher's
  limit to 106 nodes; deployed as `dispatch_v4.py` (only the `--nodes` limit differs from v3); ticks run with
  `--nodes 106`.
- **14 December, approval-v2 submissions (ledger reconciliation).** IVFFlat W4, W5 and W3
  replacements 26508941, 26508942 and 26508943 respectively replace 26505579, 26505580
  and 26505581 after the build-memory failure. A14.3 C-CLI 26508944 is the first admitted
  gate. A14.3 CLI 26508945 and A9 AG News HNSW 26508946 use shorter windows after the cuts
  of 26505570 and 26505577. All six were outstanding at the 09:17 UTC PBS check.

### 14 December 2026, 10:17 UTC — IVFFlat replacements verified

The original FAILED.json files give the precise build requirements. W3 ids (26505581)
needed 2,942 MB. W4 and W5 (26505579 and 26505580) each needed 4,993 MB.
All exceeded 2,048 MB. The earlier summary quoted the larger requirement for the group.
With the approved 8 GB build-only setting, 26508941 (W4), 26508942 (W5) and
26508943 (W3 ids) exited 0 and passed archive, gate and coverage verification.
A9 COCO W2 CLI 26508653 also passed. No duplicate attempts issued.

After stage and quota checks, approval-v2 released four IVFFlat windows on plzen1.
Each requests one node for 17 h, seed 20261201, test queries [0,1000).

| PBS job | Workload | Batch range (end excluded) |
|---|---|---|
| 26511682 | W4 | [18,20) |
| 26511683 | W5 | [18,20) |
| 26511684 | W4 | [16,18) |
| 26511685 | W5 | [16,18) |

The v2 ledger now has 22 verified windows and 106 outstanding. The shorter
A9 AG News HNSW gate 26508946 was running. A14.3 CLI 26508945 and C-CLI
26508944 were queued. The original cut attempts remain excluded.

### 14 December 2026, 13:09 UTC — A9 HNSW gate passed

The AG News W1 HNSW replacement 26508946 passed in 01:14:48. Ten further A9 windows
passed verification (26508651, 26508657, 26508659, 26508661, 26508664, 26508665,
26508669, 26508671, 26508677, 26508687). No new failure or walltime cut.

Approval-v2 dispatched the following W2 HNSW windows after stage and quota checks.
Each uses one node for up to 18 h on plzen1, seed 20261206, test queries [0,1000).
Batch ranges exclude the upper bound.

| Dataset | [0,10) | [10,19) |
|---|---|---|
| AG News | 26514028 | 26514035 |
| ArXiv | 26514029 | 26514036 |
| COCO | 26514030 | 26514037 |
| DreaMS | 26514031 | 26514038 |
| ImageNet | 26514032 | — |
| Landmark | 26514033 | — |
| Llama | 26514034 | — |

At 13:09:33 UTC PBS accounted for all 106 outstanding jobs (42 running, 64 queued).
The v2 ledger had 33 verified windows.

### 14 December 2026, 14:45 UTC — A14.3 CLI gate passed

The shorter S = 1 gate 26508945 passed archive and coverage checks. Ten A9 windows
also passed (26508667, 26508675, 26508681, 26508683, 26508685, 26508686,
26508691, 26508693, 26508697, 26508782). No new failure or walltime cut.

After stage and quota checks, approval-v2 dispatched seven first attempts on plzen1
for 11 nodes. All request 18 h. Ranges exclude the upper bound.

| PBS job | Study and arm | Nodes | Seed | Batches | Test queries |
|---|---|---:|---|---|---|
| 26515882 | A9 ImageNet W2 HNSW | 1 | 20261206 | [10,19) | [0,1000) |
| 26515883 | A9 Landmark W2 HNSW | 1 | 20261206 | [10,19) | [0,1000) |
| 26515884 | A9 Llama W2 HNSW, descriptive | 1 | 20261206 | [10,19) | [0,1000) |
| 26515885 | A14.3 W1 CLI | 2 | 20261201 | [1,21) | [0,125) |
| 26515886 | A14.3 W1 CLI | 2 | 20261201 | [1,21) | [125,250) |
| 26515887 | A14.3 W1 CLI | 2 | 20261201 | [1,21) | [250,375) |
| 26515888 | A14.3 W1 CLI | 2 | 20261201 | [1,21) | [375,500) |

At 14:45:57 UTC, 48 running and 54 queued jobs accounted for 106 nodes.
C-CLI gate 26508944 was queued. Its 37 follow-up windows remain held.

### 14 December 2026 — author removes local queue limit

The author withdrew the 106-node dispatch ceiling. PBS now controls concurrency.
Use `dispatch_v5.py --queue-all` (SHA-256 `681c92710389f337a7042086372abf54a015802c9bbc16bcc9df42227149e417`)
in groups of at most 100 jobs. Each tick reconciles scheduler state, failure markers
and completed archives. The same approval-v2, stage, per-arm admission, placement,
walltime and quota gates apply. Outstanding jobs still count against storage reserves.

### 14 December 2026 — approval-v2 queue receipts

Each window ID maps to the [v2 plan](primary/windows.json). Times are UTC.
Outputs use plzen1. The dispatcher retains reservations and full event details
in the [per-study ledgers](../EVIDENCE_INDEX.md). A submission means PBS issued
a job ID. Only a verified archive counts as passed.

<details>
<summary>Window and PBS identifiers</summary>

| Time | Event | PBS | Window | Attempt | Nodes | Walltime (h) |
|---|---|---|---|---:|---:|---:|
| 14:49:37 | submitted | 26515946 | a14.3-anchor-W1-20261201-test-cli-2-b1-21-q500-625 | 1 | 2 | 18 |
| 14:49:38 | submitted | 26515952 | a14.3-anchor-W1-20261201-test-cli-2-b1-21-q625-750 | 1 | 2 | 18 |
| 14:49:38 | submitted | 26515956 | a14.3-anchor-W1-20261201-test-cli-2-b1-21-q750-875 | 1 | 2 | 18 |
| 14:49:38 | submitted | 26515961 | a14.3-anchor-W1-20261201-test-cli-2-b1-21-q875-1000 | 1 | 2 | 18 |
| 14:49:38 | submitted | 26515966 | a9-agnews-mxbai-1024-euclidean-W1-20261206-test-hnsw-1-b10-20-q0-1000 | 1 | 1 | 18 |
| 14:49:38 | submitted | 26515971 | a9-arxiv-nomic-768-normalized-W1-20261206-test-hnsw-1-b10-20-q0-1000 | 1 | 1 | 18 |
| 14:49:39 | submitted | 26515976 | a9-coco-nomic-768-normalized-W1-20261206-test-hnsw-1-b10-20-q0-1000 | 1 | 1 | 18 |
| 14:49:39 | submitted | 26515982 | a9-dreams-W1-20261206-test-hnsw-1-b10-20-q0-1000 | 1 | 1 | 18 |
| 14:49:39 | submitted | 26515986 | a9-imagenet-align-640-normalized-W1-20261206-test-hnsw-1-b10-20-q0-1000 | 1 | 1 | 18 |
| 14:49:39 | submitted | 26515987 | a9-landmark-nomic-768-normalized-W1-20261206-test-hnsw-1-b10-20-q0-1000 | 1 | 1 | 18 |
| 14:49:39 | submitted | 26515988 | a9-llama-128-ip-W1-20261206-test-hnsw-1-b10-20-q0-1000 | 1 | 1 | 18 |
| 14:49:40 | submitted | 26515989 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q181-272 | 1 | 4 | 18 |
| 14:49:40 | submitted | 26515990 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q272-363 | 1 | 4 | 18 |
| 14:49:40 | submitted | 26515992 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q363-454 | 1 | 4 | 18 |
| 14:49:40 | submitted | 26515993 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q454-545 | 1 | 4 | 18 |
| 14:49:40 | submitted | 26515994 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q545-636 | 1 | 4 | 18 |
| 14:49:41 | submitted | 26515995 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q636-727 | 1 | 4 | 18 |
| 14:49:41 | submitted | 26515996 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q727-818 | 1 | 4 | 18 |
| 14:49:41 | submitted | 26515997 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q818-909 | 1 | 4 | 18 |
| 14:49:41 | submitted | 26515998 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q90-181 | 1 | 4 | 18 |
| 14:49:42 | submitted | 26515999 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q909-1000 | 1 | 4 | 18 |
| 14:49:42 | submitted | 26516000 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q0-90 | 1 | 4 | 18 |
| 14:49:42 | submitted | 26516001 | a14.3-anchor-W1-20261201-test-cli-1-b1-21-q125-250 | 1 | 1 | 17 |
| 14:49:42 | submitted | 26516002 | a14.3-anchor-W1-20261201-test-cli-1-b1-21-q250-375 | 1 | 1 | 17 |
| 14:49:42 | submitted | 26516003 | a14.3-anchor-W1-20261201-test-cli-1-b1-21-q375-500 | 1 | 1 | 17 |
| 14:49:42 | submitted | 26516004 | a14.3-anchor-W1-20261201-test-cli-1-b1-21-q500-625 | 1 | 1 | 17 |
| 14:49:43 | submitted | 26516005 | a14.3-anchor-W1-20261201-test-cli-1-b1-21-q625-750 | 1 | 1 | 17 |
| 14:49:43 | submitted | 26516006 | a14.3-anchor-W1-20261201-test-cli-1-b1-21-q750-875 | 1 | 1 | 17 |
| 14:49:43 | submitted | 26516007 | a14.3-anchor-W1-20261201-test-cli-1-b1-21-q875-1000 | 1 | 1 | 17 |
| 14:49:43 | submitted | 26516008 | w4-anchor-W4-20261201-test-ivfflat-1-b14-16-q0-1000 | 1 | 1 | 17 |
| 14:49:43 | submitted | 26516009 | w5-anchor-W5-20261201-test-ivfflat-1-b14-16-q0-1000 | 1 | 1 | 17 |
| 14:49:44 | submitted | 26516010 | w4-anchor-W4-20261201-test-ivfflat-1-b12-14-q0-1000 | 1 | 1 | 17 |
| 14:49:44 | submitted | 26516011 | w5-anchor-W5-20261201-test-ivfflat-1-b12-14-q0-1000 | 1 | 1 | 17 |
| 14:49:44 | submitted | 26516012 | w3-anchor-W3-20261201-ids-ivfflat-1-b18-20-q0-1000 | 1 | 1 | 17 |
| 14:49:44 | submitted | 26516013 | w3-anchor-W3-20261201-mq-ivfflat-1-b18-20-q0-1000 | 1 | 1 | 17 |
| 14:49:44 | submitted | 26516014 | w3-anchor-W3-20261201-ood-ivfflat-1-b18-20-q0-1000 | 1 | 1 | 17 |
| 14:49:45 | submitted | 26516015 | w3-anchor-W3-20261205-ids-ivfflat-1-b18-20-q0-1000 | 1 | 1 | 17 |
| 14:49:45 | submitted | 26516016 | w3-anchor-W3-20261205-mq-ivfflat-1-b18-20-q0-1000 | 1 | 1 | 17 |
| 14:49:45 | submitted | 26516017 | w3-anchor-W3-20261205-ood-ivfflat-1-b18-20-q0-1000 | 1 | 1 | 17 |
| 14:49:45 | submitted | 26516018 | w4-anchor-W4-20261201-test-ivfflat-1-b10-12-q0-1000 | 1 | 1 | 17 |
| 14:49:45 | submitted | 26516019 | w5-anchor-W5-20261201-test-ivfflat-1-b10-12-q0-1000 | 1 | 1 | 17 |
| 14:49:46 | submitted | 26516020 | w3-anchor-W3-20261201-ids-ivfflat-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:49:46 | submitted | 26516021 | w3-anchor-W3-20261201-mq-ivfflat-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:49:46 | submitted | 26516022 | w3-anchor-W3-20261201-ood-ivfflat-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:49:46 | submitted | 26516023 | w3-anchor-W3-20261205-ids-ivfflat-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:49:46 | submitted | 26516024 | w3-anchor-W3-20261205-mq-ivfflat-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:49:46 | submitted | 26516025 | w3-anchor-W3-20261205-ood-ivfflat-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:49:47 | submitted | 26516026 | w3-anchor-W3-20261201-ids-ivfflat-1-b14-16-q0-1000 | 1 | 1 | 17 |
| 14:49:47 | submitted | 26516027 | w3-anchor-W3-20261201-mq-ivfflat-1-b14-16-q0-1000 | 1 | 1 | 17 |
| 14:49:47 | submitted | 26516028 | w3-anchor-W3-20261201-ood-ivfflat-1-b14-16-q0-1000 | 1 | 1 | 17 |
| 14:49:47 | submitted | 26516029 | w3-anchor-W3-20261205-ids-ivfflat-1-b14-16-q0-1000 | 1 | 1 | 17 |
| 14:49:47 | submitted | 26516030 | w3-anchor-W3-20261205-mq-ivfflat-1-b14-16-q0-1000 | 1 | 1 | 17 |
| 14:49:48 | submitted | 26516032 | w3-anchor-W3-20261205-ood-ivfflat-1-b14-16-q0-1000 | 1 | 1 | 17 |
| 14:49:48 | submitted | 26516033 | w4-anchor-W4-20261201-test-ivfflat-1-b8-10-q0-1000 | 1 | 1 | 17 |
| 14:49:48 | submitted | 26516034 | w5-anchor-W5-20261201-test-ivfflat-1-b8-10-q0-1000 | 1 | 1 | 17 |
| 14:49:48 | submitted | 26516035 | w3-anchor-W3-20261201-ids-ivfflat-1-b12-14-q0-1000 | 1 | 1 | 17 |
| 14:49:48 | submitted | 26516036 | w3-anchor-W3-20261201-mq-ivfflat-1-b12-14-q0-1000 | 1 | 1 | 17 |
| 14:49:48 | submitted | 26516037 | w3-anchor-W3-20261201-ood-ivfflat-1-b12-14-q0-1000 | 1 | 1 | 17 |
| 14:49:49 | submitted | 26516038 | w3-anchor-W3-20261205-ids-ivfflat-1-b12-14-q0-1000 | 1 | 1 | 17 |
| 14:49:49 | submitted | 26516040 | w3-anchor-W3-20261205-mq-ivfflat-1-b12-14-q0-1000 | 1 | 1 | 17 |
| 14:49:49 | submitted | 26516041 | w3-anchor-W3-20261205-ood-ivfflat-1-b12-14-q0-1000 | 1 | 1 | 17 |
| 14:49:50 | submitted | 26516042 | w3-anchor-W3-20261201-ids-ivfflat-1-b10-12-q0-1000 | 1 | 1 | 17 |
| 14:49:50 | submitted | 26516043 | w3-anchor-W3-20261201-mq-ivfflat-1-b10-12-q0-1000 | 1 | 1 | 17 |
| 14:49:50 | submitted | 26516044 | w3-anchor-W3-20261201-ood-ivfflat-1-b10-12-q0-1000 | 1 | 1 | 17 |
| 14:49:50 | submitted | 26516045 | w3-anchor-W3-20261205-ids-ivfflat-1-b10-12-q0-1000 | 1 | 1 | 17 |
| 14:49:50 | submitted | 26516046 | w3-anchor-W3-20261205-mq-ivfflat-1-b10-12-q0-1000 | 1 | 1 | 17 |
| 14:49:50 | submitted | 26516047 | w3-anchor-W3-20261205-ood-ivfflat-1-b10-12-q0-1000 | 1 | 1 | 17 |
| 14:49:51 | submitted | 26516048 | w4-anchor-W4-20261201-test-ivfflat-1-b6-8-q0-1000 | 1 | 1 | 17 |
| 14:49:51 | submitted | 26516049 | w5-anchor-W5-20261201-test-ivfflat-1-b6-8-q0-1000 | 1 | 1 | 17 |
| 14:49:51 | submitted | 26516050 | w3-anchor-W3-20261201-ids-ivfflat-1-b8-10-q0-1000 | 1 | 1 | 17 |
| 14:49:51 | submitted | 26516051 | w3-anchor-W3-20261201-mq-ivfflat-1-b8-10-q0-1000 | 1 | 1 | 17 |
| 14:49:51 | submitted | 26516052 | w3-anchor-W3-20261201-ood-ivfflat-1-b8-10-q0-1000 | 1 | 1 | 17 |
| 14:49:51 | submitted | 26516053 | w3-anchor-W3-20261205-ids-ivfflat-1-b8-10-q0-1000 | 1 | 1 | 17 |
| 14:49:52 | submitted | 26516054 | w3-anchor-W3-20261205-mq-ivfflat-1-b8-10-q0-1000 | 1 | 1 | 17 |
| 14:49:52 | submitted | 26516055 | w3-anchor-W3-20261205-ood-ivfflat-1-b8-10-q0-1000 | 1 | 1 | 17 |
| 14:49:52 | submitted | 26516056 | w4-anchor-W4-20261201-test-ivfflat-1-b4-6-q0-1000 | 1 | 1 | 17 |
| 14:49:52 | submitted | 26516057 | w5-anchor-W5-20261201-test-ivfflat-1-b4-6-q0-1000 | 1 | 1 | 17 |
| 14:49:52 | submitted | 26516058 | w3-anchor-W3-20261201-ids-ivfflat-1-b6-8-q0-1000 | 1 | 1 | 17 |
| 14:49:52 | submitted | 26516059 | w3-anchor-W3-20261201-mq-ivfflat-1-b6-8-q0-1000 | 1 | 1 | 17 |
| 14:49:53 | submitted | 26516060 | w3-anchor-W3-20261201-ood-ivfflat-1-b6-8-q0-1000 | 1 | 1 | 17 |
| 14:49:53 | submitted | 26516061 | w3-anchor-W3-20261205-ids-ivfflat-1-b6-8-q0-1000 | 1 | 1 | 17 |
| 14:49:53 | submitted | 26516062 | w3-anchor-W3-20261205-mq-ivfflat-1-b6-8-q0-1000 | 1 | 1 | 17 |
| 14:49:53 | submitted | 26516063 | w3-anchor-W3-20261205-ood-ivfflat-1-b6-8-q0-1000 | 1 | 1 | 17 |
| 14:49:53 | submitted | 26516064 | w3-anchor-W3-20261201-ids-ivfflat-1-b4-6-q0-1000 | 1 | 1 | 17 |
| 14:49:54 | submitted | 26516065 | w3-anchor-W3-20261201-mq-ivfflat-1-b4-6-q0-1000 | 1 | 1 | 17 |
| 14:49:54 | submitted | 26516066 | w3-anchor-W3-20261201-ood-ivfflat-1-b4-6-q0-1000 | 1 | 1 | 17 |
| 14:49:54 | submitted | 26516067 | w3-anchor-W3-20261205-ids-ivfflat-1-b4-6-q0-1000 | 1 | 1 | 17 |
| 14:49:54 | submitted | 26516068 | w3-anchor-W3-20261205-mq-ivfflat-1-b4-6-q0-1000 | 1 | 1 | 17 |
| 14:49:55 | submitted | 26516069 | w3-anchor-W3-20261205-ood-ivfflat-1-b4-6-q0-1000 | 1 | 1 | 17 |
| 14:49:55 | submitted | 26516070 | w4-anchor-W4-20261201-test-ivfflat-1-b2-4-q0-1000 | 1 | 1 | 17 |
| 14:49:55 | submitted | 26516071 | w5-anchor-W5-20261201-test-ivfflat-1-b2-4-q0-1000 | 1 | 1 | 17 |
| 14:49:55 | submitted | 26516072 | w3-anchor-W3-20261201-ids-ivfflat-1-b2-4-q0-1000 | 1 | 1 | 17 |
| 14:49:56 | submitted | 26516073 | w3-anchor-W3-20261201-mq-ivfflat-1-b2-4-q0-1000 | 1 | 1 | 17 |
| 14:49:56 | submitted | 26516074 | w3-anchor-W3-20261201-ood-ivfflat-1-b2-4-q0-1000 | 1 | 1 | 17 |
| 14:49:56 | submitted | 26516075 | w3-anchor-W3-20261205-ids-ivfflat-1-b2-4-q0-1000 | 1 | 1 | 17 |
| 14:49:56 | submitted | 26516076 | w3-anchor-W3-20261205-mq-ivfflat-1-b2-4-q0-1000 | 1 | 1 | 17 |
| 14:49:56 | submitted | 26516077 | w3-anchor-W3-20261205-ood-ivfflat-1-b2-4-q0-1000 | 1 | 1 | 17 |
| 14:49:56 | submitted | 26516078 | w3-anchor-W3-20261201-mq-ivfflat-1-b0-2-q0-1000 | 1 | 1 | 17 |
| 14:49:57 | submitted | 26516079 | w3-anchor-W3-20261201-ood-ivfflat-1-b0-2-q0-1000 | 1 | 1 | 17 |
| 14:49:57 | submitted | 26516080 | w3-anchor-W3-20261205-ids-ivfflat-1-b0-2-q0-1000 | 1 | 1 | 17 |
| 14:51:33 | submitted | 26516091 | w3-anchor-W3-20261205-mq-ivfflat-1-b0-2-q0-1000 | 1 | 1 | 17 |
| 14:51:33 | submitted | 26516092 | w3-anchor-W3-20261205-ood-ivfflat-1-b0-2-q0-1000 | 1 | 1 | 17 |
| 14:51:33 | submitted | 26516093 | a9-landmark-nomic-768-normalized-W2-20261206-test-cli-1-b3-6-q0-1000 | 1 | 1 | 17 |
| 14:51:33 | submitted | 26516094 | a9-arxiv-nomic-768-normalized-W1-20261206-test-hnsw-1-b0-10-q0-1000 | 1 | 1 | 17 |
| 14:51:34 | submitted | 26516095 | a9-coco-nomic-768-normalized-W1-20261206-test-hnsw-1-b0-10-q0-1000 | 1 | 1 | 17 |
| 14:51:34 | submitted | 26516096 | a9-dreams-W1-20261206-test-hnsw-1-b0-10-q0-1000 | 1 | 1 | 17 |
| 14:51:34 | submitted | 26516097 | a9-imagenet-align-640-normalized-W1-20261206-test-hnsw-1-b0-10-q0-1000 | 1 | 1 | 17 |
| 14:51:35 | submitted | 26516098 | a9-landmark-nomic-768-normalized-W1-20261206-test-hnsw-1-b0-10-q0-1000 | 1 | 1 | 17 |
| 14:51:35 | submitted | 26516100 | a9-llama-128-ip-W1-20261206-test-hnsw-1-b0-10-q0-1000 | 1 | 1 | 17 |
| 14:51:35 | submitted | 26516101 | a9-arxiv-nomic-768-normalized-W2-20261206-test-cli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:35 | submitted | 26516102 | a9-coco-nomic-768-normalized-W1-20261206-test-cli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:35 | submitted | 26516103 | a9-coco-nomic-768-normalized-W2-20261206-test-cli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:35 | submitted | 26516104 | a9-dreams-W1-20261206-test-cli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:36 | submitted | 26516105 | a9-dreams-W2-20261206-test-cli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:36 | submitted | 26516106 | a9-imagenet-align-640-normalized-W1-20261206-test-cli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:36 | submitted | 26516107 | a9-imagenet-align-640-normalized-W2-20261206-test-cli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:36 | submitted | 26516108 | a9-landmark-nomic-768-normalized-W1-20261206-test-cli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:36 | submitted | 26516109 | a9-landmark-nomic-768-normalized-W2-20261206-test-cli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:37 | submitted | 26516110 | a9-arxiv-nomic-768-normalized-W1-20261206-test-ccli-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:51:37 | submitted | 26516111 | a9-arxiv-nomic-768-normalized-W2-20261206-test-ccli-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:51:37 | submitted | 26516112 | a9-coco-nomic-768-normalized-W1-20261206-test-ccli-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:51:37 | submitted | 26516113 | a9-coco-nomic-768-normalized-W2-20261206-test-ccli-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:51:38 | submitted | 26516114 | a9-dreams-W1-20261206-test-ccli-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:51:38 | submitted | 26516115 | a9-dreams-W2-20261206-test-ccli-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:51:38 | submitted | 26516116 | a9-imagenet-align-640-normalized-W1-20261206-test-ccli-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:51:38 | submitted | 26516117 | a9-imagenet-align-640-normalized-W2-20261206-test-ccli-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:51:39 | submitted | 26516118 | a9-landmark-nomic-768-normalized-W1-20261206-test-ccli-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:51:39 | submitted | 26516119 | a9-landmark-nomic-768-normalized-W2-20261206-test-ccli-1-b16-18-q0-1000 | 1 | 1 | 17 |
| 14:51:39 | submitted | 26516120 | a9-arxiv-nomic-768-normalized-W2-20261206-test-ccli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:39 | submitted | 26516121 | a9-coco-nomic-768-normalized-W1-20261206-test-ccli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:39 | submitted | 26516122 | a9-coco-nomic-768-normalized-W2-20261206-test-ccli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:40 | submitted | 26516123 | a9-dreams-W1-20261206-test-ccli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:40 | submitted | 26516124 | a9-dreams-W2-20261206-test-ccli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:40 | submitted | 26516125 | a9-imagenet-align-640-normalized-W1-20261206-test-ccli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:40 | submitted | 26516126 | a9-imagenet-align-640-normalized-W2-20261206-test-ccli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:40 | submitted | 26516127 | a9-landmark-nomic-768-normalized-W1-20261206-test-ccli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:41 | submitted | 26516129 | a9-landmark-nomic-768-normalized-W2-20261206-test-ccli-1-b0-3-q0-1000 | 1 | 1 | 17 |
| 14:51:41 | submitted | 26516130 | w3-anchor-W3-20261201-ids-slmi-1-b16-20-q0-1000 | 1 | 1 | 16 |
| 14:51:41 | submitted | 26516131 | w3-anchor-W3-20261201-mq-slmi-1-b16-20-q0-1000 | 1 | 1 | 16 |
| 14:51:41 | submitted | 26516132 | w3-anchor-W3-20261201-ood-slmi-1-b16-20-q0-1000 | 1 | 1 | 16 |
| 14:51:42 | submitted | 26516133 | w3-anchor-W3-20261205-ids-slmi-1-b16-20-q0-1000 | 1 | 1 | 16 |
| 14:51:42 | submitted | 26516134 | w3-anchor-W3-20261205-mq-slmi-1-b16-20-q0-1000 | 1 | 1 | 16 |
| 14:51:42 | submitted | 26516135 | w3-anchor-W3-20261205-ood-slmi-1-b16-20-q0-1000 | 1 | 1 | 16 |
| 14:51:42 | submitted | 26516136 | a9-arxiv-nomic-768-normalized-W1-20261206-test-ccli-1-b14-16-q0-1000 | 1 | 1 | 16 |
| 14:51:42 | submitted | 26516137 | a9-arxiv-nomic-768-normalized-W2-20261206-test-ccli-1-b14-16-q0-1000 | 1 | 1 | 16 |
| 14:51:42 | submitted | 26516138 | a9-coco-nomic-768-normalized-W1-20261206-test-ccli-1-b14-16-q0-1000 | 1 | 1 | 16 |
| 14:51:43 | submitted | 26516139 | a9-coco-nomic-768-normalized-W2-20261206-test-ccli-1-b14-16-q0-1000 | 1 | 1 | 16 |
| 14:51:43 | submitted | 26516140 | a9-dreams-W1-20261206-test-ccli-1-b14-16-q0-1000 | 1 | 1 | 16 |
| 14:51:43 | submitted | 26516141 | a9-dreams-W2-20261206-test-ccli-1-b14-16-q0-1000 | 1 | 1 | 16 |
| 14:51:44 | submitted | 26516142 | a9-imagenet-align-640-normalized-W1-20261206-test-ccli-1-b14-16-q0-1000 | 1 | 1 | 16 |
| 14:51:44 | submitted | 26516143 | a9-imagenet-align-640-normalized-W2-20261206-test-ccli-1-b14-16-q0-1000 | 1 | 1 | 16 |
| 14:51:44 | submitted | 26516144 | a9-landmark-nomic-768-normalized-W1-20261206-test-ccli-1-b14-16-q0-1000 | 1 | 1 | 16 |
| 14:51:44 | submitted | 26516145 | a9-landmark-nomic-768-normalized-W2-20261206-test-ccli-1-b14-16-q0-1000 | 1 | 1 | 16 |
| 14:51:44 | submitted | 26516146 | a9-arxiv-nomic-768-normalized-W1-20261206-test-slmi4-1-b0-5-q100-1000 | 1 | 1 | 16 |
| 14:51:44 | submitted | 26516147 | w4-anchor-W4-20261201-test-slmi-1-b0-5-q100-1000 | 1 | 1 | 16 |
| 14:51:45 | submitted | 26516148 | w5-anchor-W5-20261201-test-slmi-1-b0-5-q100-1000 | 1 | 1 | 16 |
| 14:51:45 | submitted | 26516149 | w3-anchor-W3-20261201-ids-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:45 | submitted | 26516150 | w3-anchor-W3-20261201-mq-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:45 | submitted | 26516151 | w3-anchor-W3-20261201-ood-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:55 | submitted | 26516152 | w3-anchor-W3-20261205-ids-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:56 | submitted | 26516153 | w3-anchor-W3-20261205-mq-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:56 | submitted | 26516154 | w3-anchor-W3-20261205-ood-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:56 | submitted | 26516155 | a9-arxiv-nomic-768-normalized-W1-20261206-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:57 | submitted | 26516156 | a9-arxiv-nomic-768-normalized-W2-20261206-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:57 | submitted | 26516157 | a9-coco-nomic-768-normalized-W1-20261206-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:57 | submitted | 26516158 | a9-coco-nomic-768-normalized-W2-20261206-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:57 | submitted | 26516159 | a9-dreams-W1-20261206-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:58 | submitted | 26516160 | a9-dreams-W2-20261206-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:58 | submitted | 26516161 | a9-imagenet-align-640-normalized-W1-20261206-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:58 | submitted | 26516162 | a9-imagenet-align-640-normalized-W2-20261206-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:59 | submitted | 26516163 | a9-landmark-nomic-768-normalized-W1-20261206-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:59 | submitted | 26516167 | a9-landmark-nomic-768-normalized-W2-20261206-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:59 | submitted | 26516169 | w4-anchor-W4-20261201-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:51:59 | submitted | 26516171 | w5-anchor-W5-20261201-test-e1-1-b12-18-q0-1000 | 1 | 1 | 16 |
| 14:52:00 | submitted | 26516172 | w4-anchor-W4-20261201-test-hnsw-1-b0-21-q100-1000 | 1 | 1 | 16 |
| 14:52:01 | submitted | 26516173 | w5-anchor-W5-20261201-test-hnsw-1-b0-21-q100-1000 | 1 | 1 | 16 |
| 14:52:01 | submitted | 26516174 | w3-anchor-W3-20261201-ids-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:01 | submitted | 26516175 | w3-anchor-W3-20261201-mq-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:01 | submitted | 26516176 | w3-anchor-W3-20261201-ood-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:02 | submitted | 26516177 | w3-anchor-W3-20261205-ids-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:02 | submitted | 26516178 | w3-anchor-W3-20261205-mq-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:53 | submitted | 26516179 | w3-anchor-W3-20261205-ood-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:54 | submitted | 26516180 | a9-arxiv-nomic-768-normalized-W1-20261206-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:54 | submitted | 26516181 | a9-arxiv-nomic-768-normalized-W2-20261206-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:55 | submitted | 26516182 | a9-coco-nomic-768-normalized-W1-20261206-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:55 | submitted | 26516183 | a9-coco-nomic-768-normalized-W2-20261206-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:56 | submitted | 26516184 | a9-dreams-W1-20261206-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:56 | submitted | 26516186 | a9-dreams-W2-20261206-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:58 | submitted | 26516188 | a9-imagenet-align-640-normalized-W1-20261206-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:58 | submitted | 26516189 | a9-imagenet-align-640-normalized-W2-20261206-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:52:59 | submitted | 26516190 | a9-landmark-nomic-768-normalized-W1-20261206-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:53:00 | submitted | 26516192 | a9-landmark-nomic-768-normalized-W2-20261206-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:53:01 | submitted | 26516193 | w4-anchor-W4-20261201-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:53:01 | submitted | 26516195 | w5-anchor-W5-20261201-test-e1-1-b6-12-q0-1000 | 1 | 1 | 16 |
| 14:53:01 | submitted | 26516196 | w3-anchor-W3-20261201-ids-slmi-1-b12-16-q0-1000 | 1 | 1 | 16 |
| 14:53:02 | submitted | 26516197 | w3-anchor-W3-20261201-mq-slmi-1-b12-16-q0-1000 | 1 | 1 | 16 |
| 14:53:02 | submitted | 26516198 | w3-anchor-W3-20261201-ood-slmi-1-b12-16-q0-1000 | 1 | 1 | 16 |
| 14:53:02 | submitted | 26516199 | w3-anchor-W3-20261205-ids-slmi-1-b12-16-q0-1000 | 1 | 1 | 16 |
| 14:53:02 | submitted | 26516200 | w3-anchor-W3-20261205-mq-slmi-1-b12-16-q0-1000 | 1 | 1 | 16 |
| 14:53:03 | submitted | 26516201 | w3-anchor-W3-20261205-ood-slmi-1-b12-16-q0-1000 | 1 | 1 | 16 |
| 14:53:32 | passed | 26508695 | a9-arxiv-nomic-768-normalized-W2-20261206-test-cli-1-b9-12-q0-1000 | 1 | 1 | 18 |
| 14:53:36 | submitted | 26516217 | w3-anchor-W3-20261201-mq-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:36 | submitted | 26516218 | w3-anchor-W3-20261201-ood-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:36 | submitted | 26516219 | w3-anchor-W3-20261205-ids-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:36 | submitted | 26516220 | w3-anchor-W3-20261205-mq-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:37 | submitted | 26516221 | w3-anchor-W3-20261205-ood-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:37 | submitted | 26516222 | a9-arxiv-nomic-768-normalized-W2-20261206-test-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:37 | submitted | 26516223 | a9-coco-nomic-768-normalized-W1-20261206-test-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:37 | submitted | 26516224 | a9-coco-nomic-768-normalized-W2-20261206-test-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:37 | submitted | 26516225 | a9-dreams-W1-20261206-test-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:37 | submitted | 26516226 | a9-dreams-W2-20261206-test-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:38 | submitted | 26516227 | a9-imagenet-align-640-normalized-W1-20261206-test-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:38 | submitted | 26516228 | a9-imagenet-align-640-normalized-W2-20261206-test-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:38 | submitted | 26516229 | a9-landmark-nomic-768-normalized-W1-20261206-test-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:39 | submitted | 26516230 | a9-landmark-nomic-768-normalized-W2-20261206-test-e1-1-b0-6-q0-1000 | 1 | 1 | 16 |
| 14:53:39 | submitted | 26516231 | w3-anchor-W3-20261201-ids-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:39 | submitted | 26516232 | w3-anchor-W3-20261201-mq-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:39 | submitted | 26516233 | w3-anchor-W3-20261201-ood-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:39 | submitted | 26516234 | w3-anchor-W3-20261205-ids-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:40 | submitted | 26516235 | w3-anchor-W3-20261205-mq-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:40 | submitted | 26516236 | w3-anchor-W3-20261205-ood-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:40 | submitted | 26516237 | a14.3-anchor-W1-20261201-test-cli-1-b1-21-q12-125 | 1 | 1 | 16 |
| 14:53:40 | submitted | 26516238 | a9-arxiv-nomic-768-normalized-W1-20261206-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:40 | submitted | 26516239 | a9-arxiv-nomic-768-normalized-W2-20261206-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:40 | submitted | 26516240 | a9-coco-nomic-768-normalized-W1-20261206-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:41 | submitted | 26516241 | a9-coco-nomic-768-normalized-W2-20261206-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:41 | submitted | 26516242 | a9-dreams-W1-20261206-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:41 | submitted | 26516243 | a9-dreams-W2-20261206-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:41 | submitted | 26516244 | a9-imagenet-align-640-normalized-W1-20261206-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:41 | submitted | 26516245 | a9-imagenet-align-640-normalized-W2-20261206-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:42 | submitted | 26516246 | a9-landmark-nomic-768-normalized-W1-20261206-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:42 | submitted | 26516247 | a9-landmark-nomic-768-normalized-W2-20261206-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:42 | submitted | 26516248 | w4-anchor-W4-20261201-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:42 | submitted | 26516249 | w5-anchor-W5-20261201-test-dli_best-1-b15-20-q0-1000 | 1 | 1 | 16 |
| 14:53:43 | submitted | 26516250 | w3-anchor-W3-20261201-ids-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:43 | submitted | 26516251 | w3-anchor-W3-20261201-mq-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:43 | submitted | 26516252 | w3-anchor-W3-20261201-ood-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:43 | submitted | 26516253 | w3-anchor-W3-20261205-ids-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:43 | submitted | 26516254 | w3-anchor-W3-20261205-mq-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:44 | submitted | 26516256 | w3-anchor-W3-20261205-ood-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:44 | submitted | 26516257 | a9-arxiv-nomic-768-normalized-W1-20261206-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:44 | submitted | 26516258 | a9-arxiv-nomic-768-normalized-W2-20261206-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:44 | submitted | 26516259 | a9-coco-nomic-768-normalized-W1-20261206-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:44 | submitted | 26516260 | a9-coco-nomic-768-normalized-W2-20261206-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:45 | submitted | 26516261 | a9-dreams-W1-20261206-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:45 | submitted | 26516262 | a9-dreams-W2-20261206-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:45 | submitted | 26516263 | a9-imagenet-align-640-normalized-W1-20261206-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:45 | submitted | 26516264 | a9-imagenet-align-640-normalized-W2-20261206-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:45 | submitted | 26516265 | a9-landmark-nomic-768-normalized-W1-20261206-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:45 | submitted | 26516266 | a9-landmark-nomic-768-normalized-W2-20261206-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:46 | submitted | 26516267 | w4-anchor-W4-20261201-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:46 | submitted | 26516268 | w5-anchor-W5-20261201-test-dli_best-1-b10-15-q0-1000 | 1 | 1 | 16 |
| 14:53:46 | submitted | 26516269 | w3-anchor-W3-20261201-ids-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:46 | submitted | 26516270 | w3-anchor-W3-20261201-mq-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:46 | submitted | 26516271 | w3-anchor-W3-20261201-ood-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:46 | submitted | 26516272 | w3-anchor-W3-20261205-ids-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:47 | submitted | 26516273 | w3-anchor-W3-20261205-mq-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:47 | submitted | 26516274 | w3-anchor-W3-20261205-ood-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:47 | submitted | 26516275 | a9-arxiv-nomic-768-normalized-W1-20261206-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:47 | submitted | 26516276 | a9-arxiv-nomic-768-normalized-W2-20261206-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:47 | submitted | 26516277 | a9-coco-nomic-768-normalized-W1-20261206-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:48 | submitted | 26516278 | a9-coco-nomic-768-normalized-W2-20261206-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:48 | submitted | 26516279 | a9-dreams-W1-20261206-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:48 | submitted | 26516280 | a9-dreams-W2-20261206-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:48 | submitted | 26516281 | a9-imagenet-align-640-normalized-W1-20261206-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:48 | submitted | 26516282 | a9-imagenet-align-640-normalized-W2-20261206-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:48 | submitted | 26516283 | a9-landmark-nomic-768-normalized-W1-20261206-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:49 | submitted | 26516284 | a9-landmark-nomic-768-normalized-W2-20261206-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:49 | submitted | 26516285 | w4-anchor-W4-20261201-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:49 | submitted | 26516286 | w5-anchor-W5-20261201-test-dli_best-1-b5-10-q0-1000 | 1 | 1 | 16 |
| 14:53:49 | submitted | 26516287 | w3-anchor-W3-20261201-ids-slmi-1-b8-12-q0-1000 | 1 | 1 | 16 |
| 14:53:50 | submitted | 26516288 | w3-anchor-W3-20261201-mq-slmi-1-b8-12-q0-1000 | 1 | 1 | 16 |
| 14:53:50 | submitted | 26516290 | w3-anchor-W3-20261201-ood-slmi-1-b8-12-q0-1000 | 1 | 1 | 16 |
| 14:53:50 | submitted | 26516291 | w3-anchor-W3-20261205-ids-slmi-1-b8-12-q0-1000 | 1 | 1 | 16 |
| 14:53:51 | submitted | 26516292 | w3-anchor-W3-20261205-mq-slmi-1-b8-12-q0-1000 | 1 | 1 | 16 |
| 14:53:51 | submitted | 26516293 | w3-anchor-W3-20261205-ood-slmi-1-b8-12-q0-1000 | 1 | 1 | 16 |
| 14:53:51 | submitted | 26516294 | w3-anchor-W3-20261201-mq-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:51 | submitted | 26516295 | w3-anchor-W3-20261201-ood-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:52 | submitted | 26516296 | w3-anchor-W3-20261205-ids-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:52 | submitted | 26516297 | w3-anchor-W3-20261205-mq-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:52 | submitted | 26516298 | w3-anchor-W3-20261205-ood-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:53 | submitted | 26516299 | a9-arxiv-nomic-768-normalized-W2-20261206-test-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:53 | submitted | 26516300 | a9-coco-nomic-768-normalized-W1-20261206-test-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:53 | submitted | 26516301 | a9-coco-nomic-768-normalized-W2-20261206-test-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:53 | submitted | 26516302 | a9-dreams-W1-20261206-test-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:53 | submitted | 26516303 | a9-dreams-W2-20261206-test-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:54 | submitted | 26516304 | a9-imagenet-align-640-normalized-W1-20261206-test-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:54 | submitted | 26516305 | a9-imagenet-align-640-normalized-W2-20261206-test-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:54 | submitted | 26516306 | a9-landmark-nomic-768-normalized-W1-20261206-test-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:54 | submitted | 26516307 | a9-landmark-nomic-768-normalized-W2-20261206-test-dli_best-1-b0-5-q0-1000 | 1 | 1 | 16 |
| 14:53:54 | submitted | 26516308 | w4-anchor-W4-20261201-test-ivfflat-1-b0-2-q100-1000 | 1 | 1 | 16 |
| 14:53:54 | submitted | 26516309 | w5-anchor-W5-20261201-test-ivfflat-1-b0-2-q100-1000 | 1 | 1 | 16 |
| 14:53:55 | submitted | 26516310 | w3-anchor-W3-20261201-ids-ivfflat-1-b0-2-q100-1000 | 1 | 1 | 16 |
| 14:53:55 | submitted | 26516311 | a9-agnews-mxbai-1024-euclidean-W1-20261206-test-hnsw-1-b0-10-q100-1000 | 1 | 1 | 16 |
| 14:53:55 | submitted | 26516312 | a9-arxiv-nomic-768-normalized-W1-20261206-test-ccli-1-b12-14-q0-1000 | 1 | 1 | 15 |
| 14:53:55 | submitted | 26516313 | a9-arxiv-nomic-768-normalized-W2-20261206-test-ccli-1-b12-14-q0-1000 | 1 | 1 | 15 |
| 14:53:56 | submitted | 26516314 | a9-coco-nomic-768-normalized-W1-20261206-test-ccli-1-b12-14-q0-1000 | 1 | 1 | 15 |
| 14:53:56 | submitted | 26516315 | a9-coco-nomic-768-normalized-W2-20261206-test-ccli-1-b12-14-q0-1000 | 1 | 1 | 15 |
| 14:53:56 | submitted | 26516316 | a9-dreams-W1-20261206-test-ccli-1-b12-14-q0-1000 | 1 | 1 | 15 |
| 14:53:56 | submitted | 26516317 | a9-dreams-W2-20261206-test-ccli-1-b12-14-q0-1000 | 1 | 1 | 15 |
| 14:53:56 | submitted | 26516318 | a9-imagenet-align-640-normalized-W1-20261206-test-ccli-1-b12-14-q0-1000 | 1 | 1 | 15 |
| 14:55:48 | submitted | 26516334 | a9-imagenet-align-640-normalized-W2-20261206-test-ccli-1-b12-14-q0-1000 | 1 | 1 | 15 |
| 14:55:48 | submitted | 26516335 | a9-landmark-nomic-768-normalized-W1-20261206-test-ccli-1-b12-14-q0-1000 | 1 | 1 | 15 |
| 14:55:49 | submitted | 26516336 | a9-landmark-nomic-768-normalized-W2-20261206-test-ccli-1-b12-14-q0-1000 | 1 | 1 | 15 |
| 14:55:49 | submitted | 26516337 | w4-anchor-W4-20261201-test-slmi-1-b14-18-q0-1000 | 1 | 1 | 15 |
| 14:55:49 | submitted | 26516338 | w5-anchor-W5-20261201-test-slmi-1-b14-18-q0-1000 | 1 | 1 | 15 |
| 14:55:49 | submitted | 26516339 | w3-anchor-W3-20261201-ids-slmi-1-b4-8-q0-1000 | 1 | 1 | 15 |
| 14:55:49 | submitted | 26516340 | w3-anchor-W3-20261201-mq-slmi-1-b4-8-q0-1000 | 1 | 1 | 15 |
| 14:55:49 | submitted | 26516341 | w3-anchor-W3-20261201-ood-slmi-1-b4-8-q0-1000 | 1 | 1 | 15 |
| 14:55:50 | submitted | 26516342 | w3-anchor-W3-20261205-ids-slmi-1-b4-8-q0-1000 | 1 | 1 | 15 |
| 14:55:50 | submitted | 26516343 | w3-anchor-W3-20261205-mq-slmi-1-b4-8-q0-1000 | 1 | 1 | 15 |
| 14:55:50 | submitted | 26516344 | w3-anchor-W3-20261205-ood-slmi-1-b4-8-q0-1000 | 1 | 1 | 15 |
| 14:55:50 | submitted | 26516345 | a9-arxiv-nomic-768-normalized-W1-20261206-test-slmi4-1-b15-19-q0-1000 | 1 | 1 | 15 |
| 14:55:50 | submitted | 26516346 | a9-arxiv-nomic-768-normalized-W2-20261206-test-slmi4-1-b15-19-q0-1000 | 1 | 1 | 15 |
| 14:55:51 | submitted | 26516347 | a9-coco-nomic-768-normalized-W1-20261206-test-slmi4-1-b15-19-q0-1000 | 1 | 1 | 15 |
| 14:55:51 | submitted | 26516348 | a9-coco-nomic-768-normalized-W2-20261206-test-slmi4-1-b15-19-q0-1000 | 1 | 1 | 15 |
| 14:55:51 | submitted | 26516349 | a9-dreams-W1-20261206-test-slmi4-1-b15-19-q0-1000 | 1 | 1 | 15 |
| 14:55:51 | submitted | 26516350 | a9-dreams-W2-20261206-test-slmi4-1-b15-19-q0-1000 | 1 | 1 | 15 |
| 14:55:51 | submitted | 26516351 | a9-imagenet-align-640-normalized-W1-20261206-test-slmi4-1-b15-19-q0-1000 | 1 | 1 | 15 |
| 14:55:51 | submitted | 26516352 | a9-imagenet-align-640-normalized-W2-20261206-test-slmi4-1-b15-19-q0-1000 | 1 | 1 | 15 |
| 14:55:52 | submitted | 26516353 | a9-landmark-nomic-768-normalized-W1-20261206-test-slmi4-1-b15-19-q0-1000 | 1 | 1 | 15 |
| 14:55:52 | submitted | 26516354 | a9-landmark-nomic-768-normalized-W2-20261206-test-slmi4-1-b15-19-q0-1000 | 1 | 1 | 15 |
| 14:55:52 | submitted | 26516355 | a9-arxiv-nomic-768-normalized-W1-20261206-test-cli-1-b0-3-q100-1000 | 1 | 1 | 15 |
| 14:55:52 | submitted | 26516356 | w4-anchor-W4-20261201-test-slmi-1-b10-14-q0-1000 | 1 | 1 | 15 |
| 14:55:52 | submitted | 26516357 | w5-anchor-W5-20261201-test-slmi-1-b10-14-q0-1000 | 1 | 1 | 15 |
| 14:55:53 | submitted | 26516359 | w3-anchor-W3-20261201-mq-slmi-1-b0-4-q0-1000 | 1 | 1 | 15 |
| 14:55:53 | submitted | 26516360 | w3-anchor-W3-20261201-ood-slmi-1-b0-4-q0-1000 | 1 | 1 | 15 |
| 14:55:53 | submitted | 26516361 | w3-anchor-W3-20261205-ids-slmi-1-b0-4-q0-1000 | 1 | 1 | 15 |
| 14:55:53 | submitted | 26516362 | w3-anchor-W3-20261205-mq-slmi-1-b0-4-q0-1000 | 1 | 1 | 15 |
| 14:55:53 | submitted | 26516363 | w3-anchor-W3-20261205-ood-slmi-1-b0-4-q0-1000 | 1 | 1 | 15 |
| 14:55:53 | submitted | 26516364 | a9-arxiv-nomic-768-normalized-W1-20261206-test-ccli-1-b0-3-q100-1000 | 1 | 1 | 15 |
| 14:55:54 | submitted | 26516365 | w3-anchor-W3-20261201-mq-hnsw-1-b0-20-q0-1000 | 1 | 1 | 15 |
| 14:55:54 | submitted | 26516366 | w3-anchor-W3-20261201-ood-hnsw-1-b0-20-q0-1000 | 1 | 1 | 15 |
| 14:55:54 | submitted | 26516367 | w3-anchor-W3-20261205-ids-hnsw-1-b0-20-q0-1000 | 1 | 1 | 15 |
| 14:55:54 | submitted | 26516368 | w3-anchor-W3-20261205-mq-hnsw-1-b0-20-q0-1000 | 1 | 1 | 15 |
| 14:55:54 | submitted | 26516369 | w3-anchor-W3-20261205-ood-hnsw-1-b0-20-q0-1000 | 1 | 1 | 15 |
| 14:55:54 | submitted | 26516370 | a9-arxiv-nomic-768-normalized-W1-20261206-test-ccli-1-b10-12-q0-1000 | 1 | 1 | 15 |
| 14:55:55 | submitted | 26516371 | a9-arxiv-nomic-768-normalized-W2-20261206-test-ccli-1-b10-12-q0-1000 | 1 | 1 | 15 |
| 14:55:55 | submitted | 26516372 | a9-coco-nomic-768-normalized-W1-20261206-test-ccli-1-b10-12-q0-1000 | 1 | 1 | 15 |
| 14:55:55 | submitted | 26516373 | a9-coco-nomic-768-normalized-W2-20261206-test-ccli-1-b10-12-q0-1000 | 1 | 1 | 15 |
| 14:55:55 | submitted | 26516374 | a9-dreams-W1-20261206-test-ccli-1-b10-12-q0-1000 | 1 | 1 | 15 |
| 14:55:55 | submitted | 26516375 | a9-dreams-W2-20261206-test-ccli-1-b10-12-q0-1000 | 1 | 1 | 15 |
| 14:55:56 | submitted | 26516376 | a9-imagenet-align-640-normalized-W1-20261206-test-ccli-1-b10-12-q0-1000 | 1 | 1 | 15 |
| 14:55:56 | submitted | 26516377 | a9-imagenet-align-640-normalized-W2-20261206-test-ccli-1-b10-12-q0-1000 | 1 | 1 | 15 |
| 14:55:56 | submitted | 26516378 | a9-landmark-nomic-768-normalized-W1-20261206-test-ccli-1-b10-12-q0-1000 | 1 | 1 | 15 |
| 14:55:56 | submitted | 26516379 | a9-landmark-nomic-768-normalized-W2-20261206-test-ccli-1-b10-12-q0-1000 | 1 | 1 | 15 |
| 14:55:56 | submitted | 26516380 | w3-anchor-W3-20261201-ids-e1-1-b0-6-q100-1000 | 1 | 1 | 14 |
| 14:55:56 | submitted | 26516381 | a9-arxiv-nomic-768-normalized-W1-20261206-test-e1-1-b0-6-q100-1000 | 1 | 1 | 14 |
| 14:55:57 | submitted | 26516382 | w4-anchor-W4-20261201-test-e1-1-b0-6-q100-1000 | 1 | 1 | 14 |
| 14:55:57 | submitted | 26516383 | w5-anchor-W5-20261201-test-e1-1-b0-6-q100-1000 | 1 | 1 | 14 |
| 14:55:57 | submitted | 26516384 | w3-anchor-W3-20261201-ids-dli_best-1-b0-5-q100-1000 | 1 | 1 | 14 |
| 14:55:57 | submitted | 26516385 | a9-arxiv-nomic-768-normalized-W1-20261206-test-dli_best-1-b0-5-q100-1000 | 1 | 1 | 14 |
| 14:55:57 | submitted | 26516386 | w4-anchor-W4-20261201-test-dli_best-1-b0-5-q100-1000 | 1 | 1 | 14 |
| 14:55:58 | submitted | 26516387 | w5-anchor-W5-20261201-test-dli_best-1-b0-5-q100-1000 | 1 | 1 | 14 |
| 14:55:58 | submitted | 26516388 | a9-arxiv-nomic-768-normalized-W1-20261206-test-ccli-1-b8-10-q0-1000 | 1 | 1 | 14 |
| 14:55:58 | submitted | 26516389 | a9-arxiv-nomic-768-normalized-W2-20261206-test-ccli-1-b8-10-q0-1000 | 1 | 1 | 14 |
| 14:55:58 | submitted | 26516390 | a9-coco-nomic-768-normalized-W1-20261206-test-ccli-1-b8-10-q0-1000 | 1 | 1 | 14 |
| 14:55:58 | submitted | 26516391 | a9-coco-nomic-768-normalized-W2-20261206-test-ccli-1-b8-10-q0-1000 | 1 | 1 | 14 |
| 14:55:58 | submitted | 26516392 | a9-dreams-W1-20261206-test-ccli-1-b8-10-q0-1000 | 1 | 1 | 14 |
| 14:55:59 | submitted | 26516393 | a9-dreams-W2-20261206-test-ccli-1-b8-10-q0-1000 | 1 | 1 | 14 |
| 14:55:59 | submitted | 26516394 | a9-imagenet-align-640-normalized-W1-20261206-test-ccli-1-b8-10-q0-1000 | 1 | 1 | 14 |
| 14:55:59 | submitted | 26516395 | a9-imagenet-align-640-normalized-W2-20261206-test-ccli-1-b8-10-q0-1000 | 1 | 1 | 14 |
| 14:55:59 | submitted | 26516396 | a9-landmark-nomic-768-normalized-W1-20261206-test-ccli-1-b8-10-q0-1000 | 1 | 1 | 14 |
| 14:55:59 | submitted | 26516397 | a9-landmark-nomic-768-normalized-W2-20261206-test-ccli-1-b8-10-q0-1000 | 1 | 1 | 14 |
| 14:56:00 | submitted | 26516398 | w3-anchor-W3-20261201-ids-slmi-1-b0-4-q100-1000 | 1 | 1 | 14 |
| 14:56:00 | submitted | 26516399 | w3-anchor-W3-20261201-ids-hnsw-1-b0-20-q100-1000 | 1 | 1 | 14 |
| 14:56:00 | submitted | 26516400 | a9-arxiv-nomic-768-normalized-W1-20261206-test-ccli-1-b6-8-q0-1000 | 1 | 1 | 13 |
| 14:56:00 | submitted | 26516401 | a9-arxiv-nomic-768-normalized-W2-20261206-test-ccli-1-b6-8-q0-1000 | 1 | 1 | 13 |
| 14:56:00 | submitted | 26516402 | a9-coco-nomic-768-normalized-W1-20261206-test-ccli-1-b6-8-q0-1000 | 1 | 1 | 13 |
| 14:56:00 | submitted | 26516403 | a9-coco-nomic-768-normalized-W2-20261206-test-ccli-1-b6-8-q0-1000 | 1 | 1 | 13 |
| 14:56:01 | submitted | 26516404 | a9-dreams-W1-20261206-test-ccli-1-b6-8-q0-1000 | 1 | 1 | 13 |
| 14:56:52 | submitted | 26516405 | a9-dreams-W2-20261206-test-ccli-1-b6-8-q0-1000 | 1 | 1 | 13 |
| 14:56:53 | submitted | 26516406 | a9-imagenet-align-640-normalized-W1-20261206-test-ccli-1-b6-8-q0-1000 | 1 | 1 | 13 |
| 14:56:53 | submitted | 26516407 | a9-imagenet-align-640-normalized-W2-20261206-test-ccli-1-b6-8-q0-1000 | 1 | 1 | 13 |
| 14:56:54 | submitted | 26516408 | a9-landmark-nomic-768-normalized-W1-20261206-test-ccli-1-b6-8-q0-1000 | 1 | 1 | 13 |
| 14:56:55 | submitted | 26516411 | a9-landmark-nomic-768-normalized-W2-20261206-test-ccli-1-b6-8-q0-1000 | 1 | 1 | 13 |
| 14:56:55 | submitted | 26516412 | a9-arxiv-nomic-768-normalized-W1-20261206-test-cli-1-b18-20-q0-1000 | 1 | 1 | 13 |
| 14:56:55 | submitted | 26516413 | a9-arxiv-nomic-768-normalized-W2-20261206-test-cli-1-b18-20-q0-1000 | 1 | 1 | 13 |
| 14:56:56 | submitted | 26516414 | a9-coco-nomic-768-normalized-W1-20261206-test-cli-1-b18-20-q0-1000 | 1 | 1 | 13 |
| 14:56:56 | submitted | 26516415 | a9-coco-nomic-768-normalized-W2-20261206-test-cli-1-b18-20-q0-1000 | 1 | 1 | 13 |
| 14:56:56 | submitted | 26516416 | a9-dreams-W1-20261206-test-cli-1-b18-20-q0-1000 | 1 | 1 | 13 |
| 14:56:57 | submitted | 26516417 | a9-dreams-W2-20261206-test-cli-1-b18-20-q0-1000 | 1 | 1 | 13 |
| 14:56:58 | submitted | 26516418 | a9-imagenet-align-640-normalized-W1-20261206-test-cli-1-b18-20-q0-1000 | 1 | 1 | 13 |
| 14:56:58 | submitted | 26516419 | a9-imagenet-align-640-normalized-W2-20261206-test-cli-1-b18-20-q0-1000 | 1 | 1 | 13 |
| 14:56:58 | submitted | 26516421 | a9-landmark-nomic-768-normalized-W1-20261206-test-cli-1-b18-20-q0-1000 | 1 | 1 | 13 |
| 14:56:58 | submitted | 26516423 | a9-landmark-nomic-768-normalized-W2-20261206-test-cli-1-b18-20-q0-1000 | 1 | 1 | 13 |
| 14:56:59 | submitted | 26516425 | a9-arxiv-nomic-768-normalized-W1-20261206-test-ccli-1-b20-21-q0-1000 | 1 | 1 | 13 |
| 14:56:59 | submitted | 26516429 | a9-arxiv-nomic-768-normalized-W2-20261206-test-ccli-1-b20-21-q0-1000 | 1 | 1 | 13 |
| 14:56:59 | submitted | 26516432 | a9-coco-nomic-768-normalized-W1-20261206-test-ccli-1-b20-21-q0-1000 | 1 | 1 | 13 |
| 14:56:59 | submitted | 26516435 | a9-coco-nomic-768-normalized-W2-20261206-test-ccli-1-b20-21-q0-1000 | 1 | 1 | 13 |
| 14:56:59 | submitted | 26516439 | a9-dreams-W1-20261206-test-ccli-1-b20-21-q0-1000 | 1 | 1 | 13 |
| 14:57:00 | submitted | 26516443 | a9-dreams-W2-20261206-test-ccli-1-b20-21-q0-1000 | 1 | 1 | 13 |
| 14:57:00 | submitted | 26516445 | a9-imagenet-align-640-normalized-W1-20261206-test-ccli-1-b20-21-q0-1000 | 1 | 1 | 13 |
| 14:57:00 | submitted | 26516447 | a9-imagenet-align-640-normalized-W2-20261206-test-ccli-1-b20-21-q0-1000 | 1 | 1 | 13 |
| 14:57:00 | submitted | 26516448 | a9-landmark-nomic-768-normalized-W1-20261206-test-ccli-1-b20-21-q0-1000 | 1 | 1 | 13 |
| 14:57:00 | submitted | 26516449 | a9-landmark-nomic-768-normalized-W2-20261206-test-ccli-1-b20-21-q0-1000 | 1 | 1 | 13 |
| 14:57:01 | submitted | 26516450 | w4-anchor-W4-20261201-test-slmi-1-b18-21-q0-1000 | 1 | 1 | 12 |
| 14:57:01 | submitted | 26516451 | w5-anchor-W5-20261201-test-slmi-1-b18-21-q0-1000 | 1 | 1 | 12 |
| 14:57:01 | submitted | 26516452 | a9-arxiv-nomic-768-normalized-W1-20261206-test-slmi4-1-b19-21-q0-1000 | 1 | 1 | 9 |
| 14:57:01 | submitted | 26516453 | a9-arxiv-nomic-768-normalized-W2-20261206-test-slmi4-1-b19-21-q0-1000 | 1 | 1 | 9 |
| 14:57:01 | submitted | 26516454 | a9-coco-nomic-768-normalized-W1-20261206-test-slmi4-1-b19-21-q0-1000 | 1 | 1 | 9 |
| 14:57:46 | passed | 26508655 | a9-dreams-W2-20261206-test-cli-1-b15-18-q0-1000 | 1 | 1 | 18 |
| 14:57:50 | submitted | 26516460 | a9-coco-nomic-768-normalized-W2-20261206-test-slmi4-1-b19-21-q0-1000 | 1 | 1 | 9 |
| 14:57:50 | submitted | 26516461 | a9-dreams-W1-20261206-test-slmi4-1-b19-21-q0-1000 | 1 | 1 | 9 |
| 14:57:51 | submitted | 26516462 | a9-dreams-W2-20261206-test-slmi4-1-b19-21-q0-1000 | 1 | 1 | 9 |
| 14:57:51 | submitted | 26516463 | a9-imagenet-align-640-normalized-W1-20261206-test-slmi4-1-b19-21-q0-1000 | 1 | 1 | 9 |
| 14:57:51 | submitted | 26516464 | a9-imagenet-align-640-normalized-W2-20261206-test-slmi4-1-b19-21-q0-1000 | 1 | 1 | 9 |
| 14:57:51 | submitted | 26516465 | a9-landmark-nomic-768-normalized-W1-20261206-test-slmi4-1-b19-21-q0-1000 | 1 | 1 | 9 |
| 14:57:52 | submitted | 26516466 | a9-landmark-nomic-768-normalized-W2-20261206-test-slmi4-1-b19-21-q0-1000 | 1 | 1 | 9 |
| 14:57:52 | submitted | 26516467 | w4-anchor-W4-20261201-test-ivfflat-1-b20-21-q0-1000 | 1 | 1 | 9 |
| 14:57:52 | submitted | 26516468 | w5-anchor-W5-20261201-test-ivfflat-1-b20-21-q0-1000 | 1 | 1 | 9 |
| 14:57:52 | submitted | 26516469 | a9-arxiv-nomic-768-normalized-W1-20261206-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:53 | submitted | 26516470 | a9-arxiv-nomic-768-normalized-W2-20261206-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:53 | submitted | 26516471 | a9-coco-nomic-768-normalized-W1-20261206-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:53 | submitted | 26516472 | a9-coco-nomic-768-normalized-W2-20261206-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:53 | submitted | 26516473 | a9-dreams-W1-20261206-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:53 | submitted | 26516474 | a9-dreams-W2-20261206-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:54 | submitted | 26516475 | a9-imagenet-align-640-normalized-W1-20261206-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:54 | submitted | 26516476 | a9-imagenet-align-640-normalized-W2-20261206-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:55 | submitted | 26516477 | a9-landmark-nomic-768-normalized-W1-20261206-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:55 | submitted | 26516478 | a9-landmark-nomic-768-normalized-W2-20261206-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:55 | submitted | 26516479 | w4-anchor-W4-20261201-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:55 | submitted | 26516480 | w5-anchor-W5-20261201-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 |
| 14:57:55 | submitted | 26516481 | a9-arxiv-nomic-768-normalized-W1-20261206-test-cli-1-b20-21-q0-1000 | 1 | 1 | 8 |
| 14:57:56 | submitted | 26516482 | a9-arxiv-nomic-768-normalized-W2-20261206-test-cli-1-b20-21-q0-1000 | 1 | 1 | 8 |
| 14:57:56 | submitted | 26516483 | a9-coco-nomic-768-normalized-W1-20261206-test-cli-1-b20-21-q0-1000 | 1 | 1 | 8 |
| 14:57:56 | submitted | 26516484 | a9-coco-nomic-768-normalized-W2-20261206-test-cli-1-b20-21-q0-1000 | 1 | 1 | 8 |
| 14:57:56 | submitted | 26516485 | a9-dreams-W1-20261206-test-cli-1-b20-21-q0-1000 | 1 | 1 | 8 |
| 14:57:57 | submitted | 26516486 | a9-dreams-W2-20261206-test-cli-1-b20-21-q0-1000 | 1 | 1 | 8 |
| 14:57:57 | submitted | 26516487 | a9-imagenet-align-640-normalized-W1-20261206-test-cli-1-b20-21-q0-1000 | 1 | 1 | 8 |
| 14:57:57 | submitted | 26516488 | a9-imagenet-align-640-normalized-W2-20261206-test-cli-1-b20-21-q0-1000 | 1 | 1 | 8 |
| 14:57:57 | submitted | 26516489 | a9-landmark-nomic-768-normalized-W1-20261206-test-cli-1-b20-21-q0-1000 | 1 | 1 | 8 |
| 14:57:57 | submitted | 26516490 | a9-landmark-nomic-768-normalized-W2-20261206-test-cli-1-b20-21-q0-1000 | 1 | 1 | 8 |
| 14:57:58 | submitted | 26516491 | a14.3-anchor-W1-20261201-test-hnsw-4-b1-21-q0-500 | 1 | 4 | 8 |
| 14:57:58 | submitted | 26516492 | a14.3-anchor-W1-20261201-test-hnsw-4-b1-21-q500-1000 | 1 | 4 | 8 |
| 14:57:58 | submitted | 26516493 | a14.3-anchor-W1-20261201-test-hnsw-2-b1-21-q500-1000 | 1 | 2 | 7 |
| 14:57:58 | submitted | 26516494 | a9-agnews-mxbai-1024-euclidean-W2-20261206-test-hnsw-1-b19-21-q0-1000 | 1 | 1 | 7 |
| 14:57:58 | submitted | 26516495 | a9-arxiv-nomic-768-normalized-W2-20261206-test-hnsw-1-b19-21-q0-1000 | 1 | 1 | 7 |
| 14:57:59 | submitted | 26516496 | a9-coco-nomic-768-normalized-W2-20261206-test-hnsw-1-b19-21-q0-1000 | 1 | 1 | 7 |
| 14:57:59 | submitted | 26516497 | a9-dreams-W2-20261206-test-hnsw-1-b19-21-q0-1000 | 1 | 1 | 7 |
| 14:57:59 | submitted | 26516498 | a9-imagenet-align-640-normalized-W2-20261206-test-hnsw-1-b19-21-q0-1000 | 1 | 1 | 7 |
| 14:57:59 | submitted | 26516499 | a9-landmark-nomic-768-normalized-W2-20261206-test-hnsw-1-b19-21-q0-1000 | 1 | 1 | 7 |
| 14:57:59 | submitted | 26516500 | a9-llama-128-ip-W2-20261206-test-hnsw-1-b19-21-q0-1000 | 1 | 1 | 7 |
| 14:57:59 | submitted | 26516501 | a14.3-anchor-W1-20261201-test-hnsw-2-b1-21-q50-500 | 1 | 2 | 7 |
| 14:58:00 | submitted | 26516502 | w3-anchor-W3-20261201-ids-e1-1-b18-20-q0-1000 | 1 | 1 | 6 |
| 14:58:00 | submitted | 26516503 | w3-anchor-W3-20261201-mq-e1-1-b18-20-q0-1000 | 1 | 1 | 6 |
| 14:58:00 | submitted | 26516504 | w3-anchor-W3-20261201-ood-e1-1-b18-20-q0-1000 | 1 | 1 | 6 |
| 14:58:00 | submitted | 26516505 | w3-anchor-W3-20261205-ids-e1-1-b18-20-q0-1000 | 1 | 1 | 6 |
| 14:58:01 | submitted | 26516506 | w3-anchor-W3-20261205-mq-e1-1-b18-20-q0-1000 | 1 | 1 | 6 |
| 14:58:01 | submitted | 26516507 | w3-anchor-W3-20261205-ood-e1-1-b18-20-q0-1000 | 1 | 1 | 6 |
| 14:58:01 | submitted | 26516508 | a9-arxiv-nomic-768-normalized-W1-20261206-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:01 | submitted | 26516509 | a9-arxiv-nomic-768-normalized-W2-20261206-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:01 | submitted | 26516510 | a9-coco-nomic-768-normalized-W1-20261206-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:01 | submitted | 26516511 | a9-coco-nomic-768-normalized-W2-20261206-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:53 | submitted | 26516512 | a9-dreams-W1-20261206-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:53 | submitted | 26516514 | a9-dreams-W2-20261206-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:54 | submitted | 26516516 | a9-imagenet-align-640-normalized-W1-20261206-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:54 | submitted | 26516517 | a9-imagenet-align-640-normalized-W2-20261206-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:55 | submitted | 26516518 | a9-landmark-nomic-768-normalized-W1-20261206-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:55 | submitted | 26516519 | a9-landmark-nomic-768-normalized-W2-20261206-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:56 | submitted | 26516520 | w4-anchor-W4-20261201-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:56 | submitted | 26516521 | w5-anchor-W5-20261201-test-dli_best-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:57 | submitted | 26516522 | a9-agnews-mxbai-1024-euclidean-W1-20261206-test-hnsw-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:57 | submitted | 26516523 | a9-arxiv-nomic-768-normalized-W1-20261206-test-hnsw-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:58 | submitted | 26516524 | a9-coco-nomic-768-normalized-W1-20261206-test-hnsw-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:58 | submitted | 26516525 | a9-dreams-W1-20261206-test-hnsw-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:58:59 | submitted | 26516526 | a9-imagenet-align-640-normalized-W1-20261206-test-hnsw-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:59:00 | submitted | 26516527 | a9-landmark-nomic-768-normalized-W1-20261206-test-hnsw-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:59:01 | submitted | 26516530 | a9-llama-128-ip-W1-20261206-test-hnsw-1-b20-21-q0-1000 | 1 | 1 | 4 |
| 14:59:48 | passed | 26508707 | a9-coco-nomic-768-normalized-W2-20261206-test-slmi4-1-b0-5-q0-1000 | 1 | 1 | 18 |

</details>

### 15 December 2026 — overnight reconciliation and recovery

See [dated recovery decisions](primary/RECOVERY_2026-12-15.md) and
[stage, dispatcher and approval hashes](../EVIDENCE_INDEX.md).
The C-CLI primary gate 26508944 passed with manifest digest
`23b6e1340b351fcd5c1188ada20df5fe966f0518fb9a76b38848e4ca883c6ee5`.
The original IVFFlat and Llama failures remain excluded. No thresholds changed.

**Isolated diagnostic.** At 10:42 UTC qsub refused the connection (15010)
before issuing a receipt. A separate PBS query also failed. After service returned,
the account history showed no new pg-primary job and the diagnostic root contained
only quota.log. The diagnostic ledger records the released reservation. At 10:44 UTC
PBS accepted 26532128 (one node, 3 h, plzen1). It replays Llama W1 b17 q805
under the original containment rule. Its ledger is `$D/diagnostic-26515988/a9.jsonl`.
Never include that job in the primary input list.

### 15 December 2026 — primary failures and submission receipts

All times UTC. Each row references the original v2 or recovery v3 plan. Walltime
cuts retain the original ID here. The twelve new DreaMS windows each reconstruct
the prefix and replace only those cuts. Infrastructure replacements use attempt 2.
Full pass hashes and reservations remain in the per-study dispatch ledgers.

| Time | Event | PBS | Window | Attempt | Nodes | Request (h) | Detail |
|---|---|---|---|---:|---:|---:|---|
| 10:37:32 | failed | 26515952 | a14.3-anchor-W1-20261201-test-cli-2-b1-21-q625-750 | 1 | 2 | 18 | exit=1 failure_marker=True |
| 10:37:37 | failed | 26515989 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q181-272 | 1 | 4 | 18 | exit=1 failure_marker=True |
| 10:38:11 | failed | 26516033 | w4-anchor-W4-20261201-test-ivfflat-1-b8-10-q0-1000 | 1 | 1 | 17 | exit=1 failure_marker=True |
| 10:38:13 | failed | 26516056 | w4-anchor-W4-20261201-test-ivfflat-1-b4-6-q0-1000 | 1 | 1 | 17 | exit=1 failure_marker=True |
| 10:38:47 | failed | 26511683 | w5-anchor-W5-20261201-test-ivfflat-1-b18-20-q0-1000 | 1 | 1 | 17 | exit=1 failure_marker=True |
| 10:38:48 | failed | 26516009 | w5-anchor-W5-20261201-test-ivfflat-1-b14-16-q0-1000 | 1 | 1 | 17 | exit=1 failure_marker=True |
| 10:38:48 | failed | 26516011 | w5-anchor-W5-20261201-test-ivfflat-1-b12-14-q0-1000 | 1 | 1 | 17 | exit=1 failure_marker=True |
| 10:38:48 | failed | 26516019 | w5-anchor-W5-20261201-test-ivfflat-1-b10-12-q0-1000 | 1 | 1 | 17 | exit=1 failure_marker=True |
| 10:38:48 | failed | 26516034 | w5-anchor-W5-20261201-test-ivfflat-1-b8-10-q0-1000 | 1 | 1 | 17 | exit=1 failure_marker=True |
| 10:38:49 | failed | 26516057 | w5-anchor-W5-20261201-test-ivfflat-1-b4-6-q0-1000 | 1 | 1 | 17 | exit=1 failure_marker=True |
| 10:38:49 | failed | 26516071 | w5-anchor-W5-20261201-test-ivfflat-1-b2-4-q0-1000 | 1 | 1 | 17 | exit=1 failure_marker=True |
| 10:39:10 | failed | 26516309 | w5-anchor-W5-20261201-test-ivfflat-1-b0-2-q100-1000 | 1 | 1 | 16 | exit=1 failure_marker=True |
| 10:39:24 | cut | 26508654 | a9-dreams-W1-20261206-test-cli-1-b15-18-q0-1000 | 1 | 1 | 18 | exit=-29 failure_marker=False |
| 10:39:36 | cut | 26508678 | a9-dreams-W1-20261206-test-cli-1-b12-15-q0-1000 | 1 | 1 | 18 | exit=-29 failure_marker=False |
| 10:40:42 | cut | 26508874 | a9-dreams-W1-20261206-test-cli-1-b6-9-q0-1000 | 1 | 1 | 18 | exit=-29 failure_marker=False |
| 10:42:06 | failed | 26515988 | a9-llama-128-ip-W1-20261206-test-hnsw-1-b10-20-q0-1000 | 1 | 1 | 18 | exit=1 failure_marker=True |
| 10:42:41 | failed | 26516111 | a9-arxiv-nomic-768-normalized-W2-20261206-test-ccli-1-b16-18-q0-1000 | 1 | 1 | 17 | CalledProcessError archive or gate check failed |
| 10:47:27 | cut | 26516473 | a9-dreams-W1-20261206-test-e1-1-b18-21-q0-1000 | 1 | 1 | 8 | exit=-29 failure_marker=False |
| 10:49:21 | failed | 26516151 | w3-anchor-W3-20261201-ood-e1-1-b12-18-q0-1000 | 1 | 1 | 16 | CalledProcessError archive or gate check failed |
| 10:52:33 | submitted | 26532170 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q133-200 | 1 | 4 | 18 |  |
| 10:52:33 | submitted | 26532173 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q266-333 | 1 | 4 | 18 |  |
| 10:52:33 | submitted | 26532174 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q333-400 | 1 | 4 | 18 |  |
| 10:52:34 | submitted | 26532175 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q466-533 | 1 | 4 | 18 |  |
| 10:52:34 | submitted | 26532176 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q533-600 | 1 | 4 | 18 |  |
| 10:52:34 | submitted | 26532177 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q66-133 | 1 | 4 | 18 |  |
| 10:52:34 | submitted | 26532178 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q666-733 | 1 | 4 | 18 |  |
| 10:52:34 | submitted | 26532179 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q733-800 | 1 | 4 | 18 |  |
| 10:52:34 | submitted | 26532180 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q866-933 | 1 | 4 | 18 |  |
| 10:52:35 | submitted | 26532181 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q933-1000 | 1 | 4 | 18 |  |
| 10:52:35 | submitted | 26532182 | a14.3-anchor-W1-20261201-test-ccli-2-b1-21-q181-272 | 1 | 2 | 18 |  |
| 10:52:35 | submitted | 26532183 | a14.3-anchor-W1-20261201-test-ccli-2-b1-21-q272-363 | 1 | 2 | 18 |  |
| 10:52:35 | submitted | 26532184 | a14.3-anchor-W1-20261201-test-ccli-2-b1-21-q363-454 | 1 | 2 | 18 |  |
| 10:52:35 | submitted | 26532185 | a14.3-anchor-W1-20261201-test-ccli-2-b1-21-q454-545 | 1 | 2 | 18 |  |
| 10:52:36 | submitted | 26532186 | a14.3-anchor-W1-20261201-test-ccli-2-b1-21-q545-636 | 1 | 2 | 18 |  |
| 10:52:36 | submitted | 26532187 | a14.3-anchor-W1-20261201-test-ccli-2-b1-21-q636-727 | 1 | 2 | 18 |  |
| 10:52:36 | submitted | 26532188 | a14.3-anchor-W1-20261201-test-ccli-2-b1-21-q727-818 | 1 | 2 | 18 |  |
| 10:52:36 | submitted | 26532189 | a14.3-anchor-W1-20261201-test-ccli-2-b1-21-q818-909 | 1 | 2 | 18 |  |
| 10:52:36 | submitted | 26532190 | a14.3-anchor-W1-20261201-test-ccli-2-b1-21-q90-181 | 1 | 2 | 18 |  |
| 10:52:36 | submitted | 26532191 | a14.3-anchor-W1-20261201-test-ccli-2-b1-21-q909-1000 | 1 | 2 | 18 |  |
| 10:52:37 | submitted | 26532192 | a14.3-anchor-W1-20261201-test-ccli-2-b1-21-q0-90 | 1 | 2 | 18 |  |
| 10:52:37 | submitted | 26532193 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q0-66 | 1 | 4 | 18 |  |
| 10:52:37 | submitted | 26532194 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q200-266 | 1 | 4 | 18 |  |
| 10:52:37 | submitted | 26532195 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q400-466 | 1 | 4 | 18 |  |
| 10:52:37 | submitted | 26532196 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q600-666 | 1 | 4 | 18 |  |
| 10:52:37 | submitted | 26532197 | a14.3-anchor-W1-20261201-test-ccli-4-b1-21-q800-866 | 1 | 4 | 18 |  |
| 10:52:38 | submitted | 26532198 | a14.3-anchor-W1-20261201-test-ccli-1-b1-21-q181-272 | 1 | 1 | 18 |  |
| 10:52:38 | submitted | 26532199 | a14.3-anchor-W1-20261201-test-ccli-1-b1-21-q272-363 | 1 | 1 | 18 |  |
| 10:52:38 | submitted | 26532200 | a14.3-anchor-W1-20261201-test-ccli-1-b1-21-q363-454 | 1 | 1 | 18 |  |
| 10:52:38 | submitted | 26532201 | a14.3-anchor-W1-20261201-test-ccli-1-b1-21-q454-545 | 1 | 1 | 18 |  |
| 10:52:38 | submitted | 26532202 | a14.3-anchor-W1-20261201-test-ccli-1-b1-21-q545-636 | 1 | 1 | 18 |  |
| 10:52:38 | submitted | 26532203 | a14.3-anchor-W1-20261201-test-ccli-1-b1-21-q636-727 | 1 | 1 | 18 |  |
| 10:52:39 | submitted | 26532204 | a14.3-anchor-W1-20261201-test-ccli-1-b1-21-q727-818 | 1 | 1 | 18 |  |
| 10:52:39 | submitted | 26532205 | a14.3-anchor-W1-20261201-test-ccli-1-b1-21-q818-909 | 1 | 1 | 18 |  |
| 10:52:39 | submitted | 26532206 | a14.3-anchor-W1-20261201-test-ccli-1-b1-21-q90-181 | 1 | 1 | 18 |  |
| 10:52:39 | submitted | 26532207 | a14.3-anchor-W1-20261201-test-ccli-1-b1-21-q909-1000 | 1 | 1 | 18 |  |
| 10:52:39 | submitted | 26532208 | a14.3-anchor-W1-20261201-test-ccli-1-b1-21-q9-90 | 1 | 1 | 17 |  |
| 10:52:54 | resume | 26532211 | a14.3-anchor-W1-20261201-test-cli-2-b1-21-q625-750 | 2 | 2 | 18 | replaces 26515952 |
| 10:52:55 | resume | 26532212 | a14.3-anchor-W1-20261201-test-cli-4-b1-21-q181-272 | 2 | 4 | 18 | replaces 26515989 |
| 10:52:55 | resume | 26532213 | a9-arxiv-nomic-768-normalized-W2-20261206-test-ccli-1-b16-18-q0-1000 | 2 | 1 | 17 | replaces 26516111 |
| 10:52:55 | resume | 26532214 | w3-anchor-W3-20261201-ood-e1-1-b12-18-q0-1000 | 2 | 1 | 16 | replaces 26516151 |
| 10:52:55 | submitted | 26532215 | a9-dreams-W1-20261206-test-cli-1-b12-13-q0-1000 | 1 | 1 | 15 |  |
| 10:52:56 | submitted | 26532216 | a9-dreams-W1-20261206-test-cli-1-b13-14-q0-1000 | 1 | 1 | 15 |  |
| 10:52:56 | submitted | 26532217 | a9-dreams-W1-20261206-test-cli-1-b14-15-q0-1000 | 1 | 1 | 15 |  |
| 10:52:56 | submitted | 26532218 | a9-dreams-W1-20261206-test-cli-1-b15-16-q0-1000 | 1 | 1 | 15 |  |
| 10:52:56 | submitted | 26532219 | a9-dreams-W1-20261206-test-cli-1-b16-17-q0-1000 | 1 | 1 | 15 |  |
| 10:52:56 | submitted | 26532220 | a9-dreams-W1-20261206-test-cli-1-b17-18-q0-1000 | 1 | 1 | 15 |  |
| 10:52:56 | submitted | 26532221 | a9-dreams-W1-20261206-test-cli-1-b6-7-q0-1000 | 1 | 1 | 15 |  |
| 10:52:57 | submitted | 26532222 | a9-dreams-W1-20261206-test-cli-1-b7-8-q0-1000 | 1 | 1 | 15 |  |
| 10:52:57 | submitted | 26532223 | a9-dreams-W1-20261206-test-cli-1-b8-9-q0-1000 | 1 | 1 | 15 |  |
| 10:52:57 | submitted | 26532224 | a9-dreams-W1-20261206-test-e1-1-b18-19-q0-1000 | 1 | 1 | 6 |  |
| 10:52:57 | submitted | 26532225 | a9-dreams-W1-20261206-test-e1-1-b19-20-q0-1000 | 1 | 1 | 6 |  |
| 10:52:57 | submitted | 26532226 | a9-dreams-W1-20261206-test-e1-1-b20-21-q0-1000 | 1 | 1 | 6 |  |
| 10:57:21 | resume | 26532238 | w4-anchor-W4-20261201-test-ivfflat-1-b4-6-q0-1000 | 2 | 1 | 17 | replaces 26516056 |
| 10:57:21 | resume | 26532239 | w4-anchor-W4-20261201-test-ivfflat-1-b8-10-q0-1000 | 2 | 1 | 17 | replaces 26516033 |
| 10:57:21 | resume | 26532240 | w5-anchor-W5-20261201-test-ivfflat-1-b0-2-q100-1000 | 2 | 1 | 16 | replaces 26516309 |
| 10:57:22 | resume | 26532241 | w5-anchor-W5-20261201-test-ivfflat-1-b10-12-q0-1000 | 2 | 1 | 17 | replaces 26516019 |
| 10:57:22 | resume | 26532242 | w5-anchor-W5-20261201-test-ivfflat-1-b12-14-q0-1000 | 2 | 1 | 17 | replaces 26516011 |
| 10:57:22 | resume | 26532243 | w5-anchor-W5-20261201-test-ivfflat-1-b14-16-q0-1000 | 2 | 1 | 17 | replaces 26516009 |
| 10:57:22 | resume | 26532244 | w5-anchor-W5-20261201-test-ivfflat-1-b18-20-q0-1000 | 2 | 1 | 17 | replaces 26511683 |
| 10:57:22 | resume | 26532245 | w5-anchor-W5-20261201-test-ivfflat-1-b2-4-q0-1000 | 2 | 1 | 17 | replaces 26516071 |
| 10:57:22 | resume | 26532246 | w5-anchor-W5-20261201-test-ivfflat-1-b4-6-q0-1000 | 2 | 1 | 17 | replaces 26516057 |
| 10:57:23 | resume | 26532247 | w5-anchor-W5-20261201-test-ivfflat-1-b8-10-q0-1000 | 2 | 1 | 17 | replaces 26516034 |

**IVFFlat amendment and tests.** 1747905 superseded the initial exclusion decision
before any IVFFlat retry. On a disposable instance of sealed 26336463, removing
one of two clusters and running VACUUM produced paired NULL aggregates and the
zero-candidate trace at one probe. The strict gate rejected it. The amended
path retained zero work and recall, and two probes returned 30 IDs. The separate
10,000-list synthetic rehearsal passed all 15 probes for both fixture queries.
W3 26516310 passed the original gate. Only W4 and W5 were retried, as listed above.
[Analyzer contract](peer-interfaces/DEC20.md) and [coverage by probe](primary/IVFFLAT_EMPTY_COUNTS_2026-12-15.csv).

### 15 December 2026, 12:15 UTC — AG News confirmed cut recovery

PBS confirmed 26515966 exit −29 at 18:00:21. The original archive is retained
and all of its rows excluded. The dated AGNEWS_RECOVERY_2026-12-15.md and
windows-v4.json were committed in 96b4e8c before submission.

Ten ended jobs passed full archive checks and were recorded in the dispatch
ledgers: 26515993, 26515994, 26515995, 26516237, 26516110, 26516140,
26516400, 26516412, 26516448 and 26516198. An additional completion,
26516197, passed during the dispatch tick. No other failure was found.

| New PBS | Workload | Batches | Queries | Nodes | Walltime |
|---|---|---|---|---:|---|
| 26533094 | A9 AG News W1 HNSW | [15,20) | [0,1000) | 1 | 17 h |
| 26533095 | A9 AG News W1 HNSW | [10,15) | [0,1000) | 1 | 13 h |

Both reconstruct from batch zero using sealed build 26336463. Stage
pg-agnews-96b4e8c inputs.sha256 is
3ae50e3d285fecc60f38e6548b0666f1b5e3c93c0877b45d77911b4e34802ab6.
Approval approval-v5-agnews-plan.json is
ec3a1aea369c6c4e2a8e66c16a5f7db61cb356b723c18216bebd9e819117cba3.
The initial approval had an old plan digest and failed before submission.
A dispatcher check also stopped before submission until the superseded AG News
cut was retained for validation. dispatch_v11.py allows only the two expressly
authorized AG News children despite the unrelated Llama HNSW hold.

The seven at-risk jobs were running on the initial PBS check. No stop, extension
or replacement was issued. A later cut must be confirmed by PBS and documented
before any replacement. The diagnostic remains outside primary input lists.

### 15 December 2026, 13:30 CET — analyzers for the primary studies (no analysis run)

- [Analysis note](primary/ANALYSIS_NOTE_2026-12-15.md) `3fe9297`, committed before the code. Author decision: empty S-LMI
  and S-LMI/4 replies with zero work stay in every denominator with recall 0 (409 rows in 39 of 84 verified windows,
  at 1, 2 or 4 probes). DEC20 updated for the independent analyzers.
- `tools/pg_primary_analysis.py`, `tools/pg_primary_inputs.py`, `tools/pg_primary_analysis.pbs`: one complete-input run
  per study (`w3-w5`, `a9`, `a14.3`). The estimator in `analyze_task43.py` is unchanged.
- Checks: synthetic end-to-end runs of all three studies (families, pairing, replication, refusal of incomplete inputs).
  On the cluster, one verified window per study, arm and shard count (26), plus three S-LMI windows with empty
  replies, were read for admission only: every row count matched. No recall, work or time summary was computed or shown.
- PBS no longer holds 26 of the 564 admitted jobs. Nodes of the other 538 are saved in
  `lmi-metacentrum/pg-primary-hosts-20261215.json` (brno2), sha256
  `dea8ee88ffcaa59c909c600e329979e714a32e9657cd8af6e0d2ae83f4e233c7`. Later jobs must be added before PBS drops them.

### 15 December 2026, 15:15 CET — three descriptive studies released

Independent agreement recorded in the Qdrant repository (`5e40c0df7`, `bfcc9a1b5`, `3f65cf367`): F-PG matched cleanup
(14,237 values), M-PG used footprint (448) and A12-PG (14,971, after the author's `search_s` decision). Results pages were
generated from the committed outputs. The released F-PG W2 rows against HNSW and IVFFlat keep their numbers and now
carry a correction. Six more primary windows passed at 13:41 UTC: 26516159, 26516418, 26516421, 26516439, 26516445
and 26516199. The [Llama diagnostic](primary/LLAMA_DIAGNOSTIC_2026-12-15.md) ended and changes no primary row.

### 15 December 2026, 16:20 CET — six walltime cuts confirmed

[Recovery note](primary/CUTS_RECOVERY_2026-12-15.md) and `windows-v5.json` `a5633442…` (675 windows). Cuts recorded in the
ledgers: 26516130, 26516131, 26516133, 26516134, 26516135, 26516416. Eleven jobs passed archive checks in the same tick:
26515996, 26515997, 26515998, 26515999, 26516337, 26516114, 26516136, 26516316, 26516349, 26516132 and 26516196.

**Submitted at 15:21 UTC, all attempt 1, one node each.** Stage `pg-cuts-1a7a6d0` inputs.sha256 `481d2944…`, `dispatch_v12.py`
`a5936b31…`, `approval-v6-cuts.json` pin `b66e5e21…`.

| Window | b16 | b17 | b18 | b19 | Walltime |
|---|---|---|---|---|---|
| W3 ids 20261201 S-LMI | 26539601 | 26539602 | 26539603 | 26539604 | 16 h |
| W3 mq 20261201 S-LMI | 26539605 | 26539606 | 26539607 | 26539608 | 16 h |
| W3 ids 20261205 S-LMI | 26539609 | 26539610 | 26539611 | 26539612 | 16 h |
| W3 mq 20261205 S-LMI | 26539613 | 26539615 | 26539616 | 26539617 | 16 h |
| W3 ood 20261205 S-LMI | 26539618 | 26539619 | 26539620 | 26539621 | 16 h |
| A9 DreaMS W1 CLI | — | — | 26539622 | 26539623 | 14 h |

Ledger after submission: 581 verified, 93 submitted or running, 1 failed (Llama), 675 windows. Nodes of 555 jobs are saved in
`lmi-metacentrum/pg-primary-hosts-20261215b.json` (brno2), sha256
`3031849f5be37ec9341628ada664023de36653875b323835702c4f8acb3131bb`.

### 15 December 2026, 19:25 CET — thirteen windows verified, no new cuts

Passed archive checks: 26516000, 26516491, 26516492 (A14.3); 26516242, 26516374, 26516392, 26532224, 26532225, 26532226
(A9 DreaMS W1); 26532238 (W4) and 26532240, 26532245, 26532246 (W5). The last four are IVFFlat attempt-2 windows. Each
evaluated batch that has an empty reply (W4 4 and 5; W5 1 to 5) has exactly one, at 1 probe. The audits verified.

Ledger: 594 verified, 80 running or queued, 1 failed (Llama), 675 windows. No submission in this tick. Nodes of 568 jobs:
`lmi-metacentrum/pg-primary-hosts-20261215c.json` (brno2), sha256
`d5b21113583e8d5cb18389f61745b5fac64494535a305955ddc61f69417ae9d9`.

### 16 December 2026, 03:09 CET — 22 windows verified, eight storage failures resubmitted

Passed archive checks: 26532170, 26532173, 26532174, 26532175, 26532176 (A14.3 C-CLI S=4); 26532213 (A9 Arxiv W2 C-CLI,
attempt 2), 26532215–26532223 (A9 DreaMS W1 CLI), 26533095 (A9 AG News W1 HNSW, batches 10–14); 26532239 (W4) and
26532241–26532244, 26532247 (W5), all six IVFFlat attempt 2. **Every W4 and W5 window is verified.**

Failed, exit 1, storage access refused: 26539603, 26539606, 26539607, 26539617, 26539618, 26539619, 26539620, 26539621.
[Recovery note](primary/STORAGE_RECOVERY_2026-12-16.md), committed as `c3344d1` before submission. Attempt 2, same order:
26547413, 26547414, 26547415, 26547416, 26547417, 26547418, 26547419, 26547420. Same stage, plan and dispatcher as the cuts.
Approval `approval-v7-storage.json`, sha256 `ff9f13a17c4146403338a25fa7eae6cfdb493bf1b29a06135228503e07b278eb`.

The [empty-reply report](primary/IVFFLAT_EMPTY_COUNTS_2026-12-15.csv) is regenerated with all 630 cells verified; the 330
earlier cells are unchanged. 18 measured queries are empty, all at 1 probe, in 14 of 42 batches: one per batch, except two
in each of W5 batches 10 to 13. The 15 December entry covered only the first four windows.

Ledger: 616 verified, 46 running, 12 queued, 1 failed (Llama), 675 windows. No walltime cut. Nodes of 590 jobs:
`lmi-metacentrum/pg-primary-hosts-20261216a.json` (brno2), sha256
`009d79a12e7c5e7ae7590e215fbcb5d90fc9c2ff2ee90a207c0a5cb582811756`.

### 16 December 2026, 11:56 CET — 54 windows verified, three failures held for a decision

Passed archive checks: 26532177–26532208 and 26532211 (33 A14.3); 26533094, 26539622, 26539623 (A9); 26532214 (W3 E1);
26539601, 26539604, 26539605, 26539608, 26539609, 26539610, 26539611, 26539613, 26539615 (W3 S-LMI) and the eight
attempt-2 windows 26547413–26547420. **Every A9 window is verified except Llama W1 26515988**, which stays unavailable.

Failed, exit 1: 26539602, 26539612, 26539616. Rebuild records were lost in the 15 December storage fault
([note](primary/STORAGE_RECOVERY_2026-12-16.md)). Not resubmitted.

Ledger: 670 verified, 1 queued (26532212, A14.3 CLI S=4), 4 failed, 675 windows. No walltime cut. Nodes of 644 jobs:
`lmi-metacentrum/pg-primary-hosts-20261216b.json` (brno2), sha256
`910c6ccf34c5ebe054e6b6cdc12d3a537f1b92046f3b67f664e76c1ad238d335`.

### 16 December 2026, after 12:07 CET — three W3 reruns and the A9 analysis submitted

Attempt 2 of 26539602, 26539612 and 26539616: 26552549, 26552551, 26552552 ([decision](primary/STORAGE_RECOVERY_2026-12-16.md),
`05f6d65`, committed before submission). Approval `approval-v8-storage.json`, sha256
`fea1c8bc9f7e7086735ecc1acd9a7c1e385f04e15a1b72d622c40f29b4bb42f0`.

A9-PG analysis: job 26552772, 8 CPUs, 96 GB, 6 h ([frozen inputs](primary/A9_ANALYSIS_2026-12-16.md), `926e10f`).

### 16 December 2026, 14:11 CET — A9 analysis finished, no new cuts

Job 26552772 passed (exit 0, 18 minutes). [Output hash](primary/A9_ANALYSIS_2026-12-16.md) committed before reading.
Running: 26552549, 26552551, 26552552 (W3 attempt 2), all rebuilding after 2 of 16 h. Queued: 26532212 (A14.3 CLI S=4), which
waits for adan40, adan43, adan46 and adan47 together, as fixed in the 15 December recovery. No submission in this check.

### 16 December 2026, 14:15 CET — stuck A14.3 job replaced

26532212 (A14.3 CLI S=4, queries 181–271) was withdrawn by author decision before it started. Attempt 3 is 26557171, on any
four adan machines except adan42 ([note](primary/PLACEMENT_2026-12-16.md), `1b836cb`, committed before submission).
Dispatcher `dispatch_v13.py` is `tools/pg_primary_dispatch.py` at that commit. Approval `approval-v9-placement.json`, sha256
`5b9a1e84dc323c5ca6c5bdda5def949fcded37a8d6ec62805727248fe35a8c3a`.

### 16 December 2026 — A9-PG released

Second analyzer agreed ([comparison](primary/A9_ANALYSIS_2026-12-16.md)). [Results](A9_PG_RESULTS.md).

### 16–17 December 2026 — campaign complete, W3–W5-PG released

Verified: 26552549, 26552551 and 26552552 (W3 S-LMI, attempt 2) and 26557171 (A14.3 CLI S = 4, attempt 3, on adan18, adan38,
adan39 and adan43). **674 of 675 windows are verified.** No walltime cut since 15 December.

| Analysis job | Study | Frozen inputs | Output hash | Outcome |
|---|---|---|---|---|
| 26570671 | W3–W5 | `68b421c` | `2b5eab1` | exit 0, 8 minutes; second analyzer agreed; [released](W3_W5_PG_RESULTS.md) |
| 26572416 | A14.3 | `53d7f9f` | `0e3f95b` | exit 0, 3 minutes; second analyzer agreed after one correction there; [released](A14_3_PG_RESULTS.md) |

Jobs of the metric follow-up and the page-reuse check are listed on their own branch. [Page-reuse results](PAGE_REUSE_RESULTS.md).
