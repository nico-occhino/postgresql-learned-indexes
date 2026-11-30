# PostgreSQL CLI final-benchmark replication extension

**Status: FROZEN — 29 November 2026.**

**Selected option: A.**

The author approved the Option A protocol and cluster submission
on 29 November 2026. Freeze recorded at `2026-11-29T18:00:29+01:00` (Europe/Rome)
from the reviewed readiness revision
`3044e74800428dfc3e23e6e25830381c4f728a35`.
The commit introducing this header is the freeze commit. Option A
fixes the seed, arms, panels, budgets, audit positions, windows and
analysis. Cluster submission still requires release and stage
admission.

## 1. Scope and source pins

This extends the PostgreSQL transfer question in final-benchmark §9.
That section covers W1 and W2 with DLI and pgvector baselines. This
draft adds **CLI**, **CLI-I** and exploratory **C-CLI** on W1–W3 under the §3.6/A5 CLI
extension, with W3 added explicitly for drift. Existing baseline
protocols and results remain independent. The primary within-engine
contrast is CLI-I versus CLI. Comparisons involving C-CLI are
exploratory, even if all batches attain the target. Cross-engine comparisons use matching
arms, seeds, panels and work units when the corresponding Qdrant
runs are available. No common latency scale is assumed.

| Qdrant source | Commit | SHA-256 |
|---|---|---|
| `research/dli/cli/CLI_SHARED_SPEC.md` | `2261ddded71a438baccd1aa1858d6ebe5a80a382` | `8ad6afc0f3180001230fc5c0e040e28c5e2754dc23dd41d6a017a3b0e695de03` |
| `research/dli/cli/CLI_PILOT_PREREGISTRATION.md` | `21cf4eaa1b8847091f1675c8981126086dab5edf` | `53d297da89e8106738bef2d9a8d9d384fa9605dc9aba5e2d02075c3afe554b7c` |
| `research/dli/final_benchmark/PREREGISTRATION.md` | `21cf4eaa1b8847091f1675c8981126086dab5edf` | `51db95dc4ea7c6331d10d6a180365163f1789542a6a4f934b7605ba94a9784ce` |
| `research/dli/cli/CLI_PILOT_PREREGISTRATION.md` §8 | `0665c528e3269b58266e0a7ef947b1597dff43b1` | `1cb7e63c870e9a8d75584c9fc46ae1e16cede5ee4b2d9b3e202137e548f90bf0` |
| `research/dli/cli/evidence/pilot-mlp-selection.json` | `0665c528e3269b58266e0a7ef947b1597dff43b1` | `8f14e45b3bd3de3fde3785ffd55a8956805da0f7797dba151c7197d8743e1e57` |
| `research/dli/cli/CLI_PILOT_PREREGISTRATION.md` §8 completion | `d5df19192315bf7bc8367407803c966bfe142305` | `b32078c2eb78d1ea9d15cf4c617788a871a34cf0b1f6d26ea232da573f91a38a` |
| `research/dli/cli/CLI_SHARED_SPEC.md` Addendum C1 | `3e601a0948a03f5e18dea642e06c57ac754928e4` | `9bd7bec3e3677160fd874ebe4507260fb5282be324a6ec3be185eb8fae259642` |
| `research/dli/cli/CLI_PILOT_PREREGISTRATION.md` §9 | `73ea462f8f213964e7304e5c082bf03423bcbce1` | `afb36ba1f005edda3ae940c0579cd3ed328226796031cce2d3924e58d16aeae9` |
| `research/dli/cli/evidence/pilot-ccli-final.json` | `73ea462f8f213964e7304e5c082bf03423bcbce1` | `3f53ec543371c476ab24682a671ef3d80d0bbaf2a71e49fa81bf8cb04bb6bc62` |

## 2. Arms and shared selection

| Arm | Drift | Common growth |
|---|---|---|
| CLI | Mean pre-maintenance router entropy on the batch's inserted rows exceeds fixed H_init by >0.3 bits. Empty inserted sets have no observation. | Allocated buckets strictly exceed 10 times the count at the last successful DEDRIFT publication, initialized at build. |
| CLI-I | On the post-mutation visible census, max × allocated × 1,000 ≥ 8,000 × live, including empty allocated buckets. An empty index never fires. | Identical to CLI. |

Use CPU trainer seed 42, hidden width 128, spherical k-means with 20
iterations, Adam 1e-3 and batch size 256, 30 build epochs and 20
fine-tune epochs. A maintenance uses replay target floor(0.02 ×
live) capped by the eligible census. Log configured and executed
epochs and target, eligible and realized replay counts per batch.
Train from the current LMI1 weights outside database locks and
run maintenance after each committed mutation batch. VACUUM
follows delete batches with index cleanup on, before maintenance.
A deferral that persists under the isolated harness fails the
required snapshot gate.

**All three arms use b_max = 500.** Qdrant selected the MLP
capacity for CLI and CLI-I. Its W1 validation
means for G1 W@0.90 were 11,783 (500), 12,674 (1,000) and
18,641 (2,000). The W1 candidates and all eight completed pilot
runs at the selection pin passed the gates and bracketed 0.90.
The completion addendum verifies the ninth run, W3 at 500.
All nine passed and bracketed 0.90 in every batch and panel,
and the W1-based choice stayed at 500. The selected capacity
is the lower edge of the grid.
PostgreSQL imports it without a selection run.

**Exploratory C-CLI also uses b_max = 500.** Qdrant's separate C-CLI
pilot selected it from W1 validation batches 1–20. The mean G1
W@0.90 was 5,085 at 500, 7,296 at 1,000 and 11,889 at 2,000.
All nine runs passed and bracketed 0.90 in every batch and panel.
The choice sits at the lower edge of the grid.

C1 admits C-CLI as an exploratory arm. It uses unit Float32 centroids, dot
product routing with lower stable-ID ties and only the growth
trigger. Splits replace the parent centroid and append child
centroids. DEDRIFT replaces selected centroids in stable-ID order
and appends any extra centers. There is no entropy baseline,
replay, or fine-tuning.

## 3. Identical streams, panels and PostgreSQL gold

Use the shared 1M SISAP23 CLIP-768 corpus and the exact archived
mutation and query artifacts for plan seed **20261201**. The second
seed remains with the Qdrant study. Under recommended option A,
retain CLI and C-CLI on W1–W3, and CLI-I on W2 and W3. Option B
has the same scope except that W3 keeps MQ only.

| Workload | All snapshots to collect | Batches used for mean contrasts | Test panels |
|---|---|---|---|
| W1 Insert-only | 0–20 | 1–20 | `test`, 1,000 queries |
| W2 Constant-R, random deletion | 0–20 | 1–20 | `test`, 1,000 queries |
| W3 Shift | 0–19 | 0–19 | `mq`, `ids`, `ood`, 1,000 each per snapshot |

Uniform panels reuse the parent panel seed 20261203. W3 uses the matching per-plan holdouts and
batch-specific IDS queries. Independently verify corpus prefix,
plan seed/scenario, ordered query IDs and input bytes, and every
batch's live ID count and SHA-256. Seed 20261202 stays outside the
primary and replication data. Batch 0 for W1 and W2 is descriptive.

**PostgreSQL G1.** Use each snapshot's exhaustive stored raw
`halfvec` cosine order. Compute exact `<=>` scores with an
independent sequential SQL path and a stable point-ID tie-break;
validate stored bits by read-back and independently audit the
first ordered query in every batch/panel with a full Float64 cosine
scan. For all queries, the validator recomputes recall from the
returned IDs and the SQL oracle and checks both execution paths. Use score = 1 − distance.
For each query emit top-30 IDs, the rank-30 score and the set of
all live IDs whose score is at least s30 − ε. Retain the parent's
ε = 768 × 2⁻²⁴ for the primary cross-engine comparison and report
strict top-30 overlap separately. Compute G1 recall as |unique
returned IDs ∩ tie set| / 30, capped at one. Also report overlap
against the archived source gold and the share of queries with
a score-1 neighbor. Qdrant's normalized-storage G1 tie sets differ
from PostgreSQL's and are not imported as PostgreSQL gold.

## 4. Work grid and frozen-analysis proposal

The parent grid is 1K, 2K, 3.5K, 5K, 7K, 10K, 14K, 20K, 28K,
40K, 50K, 56K, 80K, 113K, 160K, 226K and 320K. Use the selected
option's exact per-batch, per-panel subsets from
[the window design receipt](CLI_PG_REPLICATION_OPTIONS.json).
Take the union of the validation pilot's CLI and C-CLI brackets
for 0.90 recall and 50,000 scored, plus one available grid point
outside each end of each bracket. If finite-budget validation
never reaches recall 0.90, retain the two highest finite points
for that curve. If validation never reaches 50,000 scored, no
fixed-work bracket is added for that curve. Use the same retained
settings for all retained arms at each snapshot. CLI-I borrows
the shared grid and may have additional censored results.

Run the 2M exhaustive CLI control at 32 fixed positions per
batch/panel, using indices floor(j × n / 32) for j = 0–31 in
the archived query order. It remains outside the work/recall
curves. Exact PostgreSQL SQL gold and the archived source gold
comparison retain all 1,000 queries per retained panel. Count
vectors scored after resolving visibility, including whole-bucket
overshoot. Each row stores the
requested budget and work separately. Use exact named CLI plans.
A sequential fallback fails the scan gate.

- **Primary W@0.90** is mean actual vectors scored at the first
  measured crossing of mean G1 Recall@30 = 0.90, with linear
  interpolation between bracketing points. Store endpoints and
  fraction. If the first point already reaches 0.90, flag its
  work as an upper bound. If there is no crossing, report not
  attained. Do not extrapolate.
- **Secondary R@30 at 50K** interpolates mean G1 recall at 50,000
  actual vectors scored. A missing bracket is reported. Merely
  asking for a 50K soft budget does not establish that work.
- **Paired inference.** For each workload/panel use
  10,000 batch-stratified query bootstrap resamples with seed
  20261204. Within each batch, keep query pairing across arms,
  grids and engines, and equally weight included batches.
  Recompute the grid means and crossings per draw on the
  original jointly attained batch set. Disclose draws that
  cannot bracket a fixed estimand. Report mean W of CLI-I divided
  by mean W of CLI, plus the paired difference in R@30 at 50K.
  Report 95% percentile intervals, joint attainment share and
  the share of valid bootstrap draws. Ratios with fewer than
  80% jointly attained batches are descriptive. The one-seed
  result does not estimate variation between mutation streams.
- If latency is recorded in the final release, use server-side
  warm, single-client timings in a separate untraced pass with
  the same results and named plan. Only compare latency under
  the same PostgreSQL job/node protocol. Report the first
  measured grid setting reaching 0.90. No cross-engine latency
  speedup is a primary claim.

For the shared §7 record, save per batch the live census and size
histogram/max/mean, allocated count, path and both trigger flags,
H_batch/H_init and batch mean/max logits, buckets split, created and
removed, residual overflow, reassignments, L_route for untouched
rows, fine-tune epochs and cost, train/replay counts, sampling seeds
and hashes, router/model digest and publication status, exact
coverage and membership checks, work and recall rows. Separately
record physical slots, tombstones, visibility probes, vectors
scored, WAL bytes, phase/lock times, size, hardware, threads and
database build/runtime identity. Distinguish unsupported, missing
and zero counters. Record model and storage changes and negative
results on the retained seed.

## 5. Release and per-job gates

1. **Identity and integrity.** Use the exact pushed source commit and
   separate release artifacts from one approved stage. Validate
   release `vector.so` SHA-256, compiler/runtime/thread pins, absent
   fault hooks, plan/corpus/query/selection hashes, frozen protocol
   hash and `inputs.sha256`. The driver and an independent
   validator must be included and verified. Validate scratch space
   and resource allocation before opening any test panel.
2. **Unit and MVCC.** Run G1 and the native known-answer sequence on
   a disposable fixture in the release environment. Exercise G2
   HOT/non-HOT updates, deletes, rollback, VACUUM, old snapshots
   and reused TIDs. At each real snapshot require equality of
   visible TID membership and independent heap ledger. Validate
   affected argmax and preservation of untouched assignments.
3. **Recovery and concurrency.** Require release-equivalent G3
   and G4 receipts, including the never-crashed twin, selected
   page damage, and prepared reader/writer publication behavior.
   Fixture hooks are only in the test build. The recorded release
   binary remains hook-free.
4. **Trainer and DEDRIFT.** Require G5's pinned sampling and LMI1
   results and the G6 W1/W3/delete receipts with exact SQL.
   W1 and W3 G6 only exercised split publication. The separate
   [native DEDRIFT gate](CLI_DEDRIFT_PUBLICATION_EVIDENCE.json)
   forces entropy and CLI-I imbalance individually. It requires
   real training, selected generation 2, new baseline, affected
   argmax, untouched membership, and stored-halfvec exact parity.
   Both cases passed locally. Repeat before admitting the primary
   release, even if the benchmark streams never fire.
5. **Completeness and independent oracle.** Require every
   (batch, panel, query, arm, registered budget) row and the
   32-query control sample. Require 1,000 evenly spaced
   stored-vector read-backs at first and last snapshots per window
   against corpus bits. Exhaustive-budget G1 mean recall must be
   at least 0.999 on each batch/panel sample. This verifies the
   sampled exhaustive path and does not bound rare failures
   outside the sample. Require monotone
   work per query along the grid and exact no-fallback plan
   evidence. Record first failure and preserve that archive.
   A failed scientific gate stops the affected workload. No
   silent retries or data-dependent design changes.
6. **Publish evidence.** Copy immutable artifacts under
   `Research-Results/<run>`. Verify `SHA256SUMS` against the copied
   files before analysis. Keep failed and negative results, record
   code/run identifiers and record verifier commands.

## 6. Staging and walltime

The recommended single-seed design is **option A** in the
[readiness report](CLI_PG_REPLICATION_READINESS.md) and its
[machine-readable manifest](CLI_PG_REPLICATION_OPTIONS.json).
The manifest SHA-256 is
`9545019e088b07939abec2b819e4bda1eefda2dc897da48826592ff962bbfd33`.
A retains every planned W3 panel, costs 309 requested node-hours
across 17 windows, and takes 45 hours in the eight-slot model.
B retains MQ and costs 192 node-hours across 11 windows with a
25-hour modeled makespan. Each arm/window requests at most 24 h,
replays from batch 0 through its last batch, and evaluates exactly
the inclusive range in the manifest. The merged independent
receipts must cover each kept batch exactly once. The local
[window gate](CLI_PG_REPLICATION_READINESS.md#local-window-runner-gate)
passed for CLI, CLI-I and C-CLI.

The stage is immutable and sourced from an advertised pushed
commit. The launcher checks the source, plan, corpus, runtime,
release receipt and option manifest. The validator independently
replays the ledger and checks the assigned records. The analyzer
admits only complete, disjoint window coverage. Full raw receipts
remain outside Git.

The launcher binds the selected option and this frozen protocol
to the checksummed stage. The hook-free runtime and its binary-bound
gate receipt are required before launch.


## A1. Killed-arm and incomplete-window rule — approved 30 November 2026

The author approved the prospective rule proposed in
[the walltime audit](CLI_PG_WALLTIME_AUDIT_2026-11-30.md)
at `e652df9a3abf651a0e4907973c8a7ef66965aec3`. It applies
to remaining windows. The frozen cohorts, estimands,
thresholds and independent gates retain their definitions.

1. A window terminated by walltime, a reboot reservation or
   infrastructure fails completeness if a required batch or
   artifact is absent. Record its job ID, cause, independently
   verified completed batches, missing batches and archive hashes.
2. Any confirmatory or replication contrast requiring that
   incomplete arm has a missing result. Complete prespecified
   contrasts retain their own decisions.
3. Completed batches may contribute **incomplete, descriptive**
   findings only if the immutable archive and independent
   per-batch gates verify. Pair on those same batch and query
   keys and apply frozen interpolation and bootstrap rules to
   that subset. Assign no better, equivalent or worse label.
   Batches without independently verified evidence contribute
   no quantitative estimates.
4. Any rerun or extension requires separate author approval.
   Each fresh job remains within 24 hours and replays its full
   required prefix.

Recorded before further submission at `2026-11-30T14:51:42+01:00`.


## A2. W3 slow-host window partition — 30 November 2026

The author authorized the execution repartition for remaining
W3 windows before submission. The original 0–8 receipts remain
eligible. Every replacement replays from batch 0 through its
endpoint and evaluates only its disjoint assigned range. The
plan, seed, arms, capacity, panels, grids, query sampling,
gold, gates and estimands retain their frozen definitions.

The window model uses the maximum observed seconds per unit
of work for each arm and phase, including verified W1/W2
measurements on their actual hosts. For W3 measurements on
adan or haldan, it charges a 2× slow-host transfer to account
for possible zenon placement. It uses maxima across host
observations and batches. Exact SQL was not timed separately
in the archive. The model charges the uninstrumented remainder
of each job's PBS walltime, including setup, exact work,
untraced overhead, validation and archiving, to its exact
score workload and takes the slowest normalized job value.
Grid work uses the largest observed aggregate overshoot per
arm. Replay includes the full prefix in every projected job.
Requests retain the 1.5× margin, rounded up to whole hours.

| Arm | Former window | Slow-host estimate, h | With margin, h | Final windows and requests, h |
|---|---|---:|---:|---|
| CLI | 9–13 | 20.71 | 32 | 9–11 (19), 12–13 (14) |
| CLI | 14–18 | 20.38 | 31 | 14–16 (20), 17–18 (15) |
| CLI | 19–19 | 6.14 | 10 | 19–19 (10) |
| CLI-I | 9–13 | 21.70 | 33 | 9–11 (20), 12–13 (15) |
| CLI-I | 14–18 | 21.44 | 33 | 14–16 (21), 17–18 (15) |
| CLI-I | 19–19 | 6.40 | 10 | 19–19 (10) |
| C-CLI | 9–13 | 14.00 | 21 | 9–13 (21) |
| C-CLI | 14–18 | 14.06 | 22 | 14–18 (22) |
| C-CLI | 19–19 | 4.97 | 8 | 19–19 (8) |

The two longer windows require splitting for CLI and CLI-I.
C-CLI retains the original boundaries. The thirteen remaining
requests range from 8 to 22 h. Every endpoint appears exactly
once per arm. The account's eight-PostgreSQL-job limit applies
across running and queued windows. Any extension requires
author approval.

[Observed timing summary](CLI_PG_W3_c34a89db54d69ec84dc5445a645a944abb88f4ffb6ae3fac0742807d94908f1a_TIMING.json),
SHA-256 `c34a89db54d69ec84dc5445a645a944abb88f4ffb6ae3fac0742807d94908f1a`.
[Execution manifest](CLI_PG_W3_EXECUTION_WINDOWS.json),
SHA-256 `0d5bcd491ab6e6477f8a0d3509680f25a40251a5817377ba7b52ed6a2e7ee7f9`.
[Projection code](../../native/cli/experiments/project_remaining_w3.py)

## A3. Independent W3 prefix replays and descriptive boundary comparison — 30 November 2026

Each W3 window starts a fresh database, replays every batch from
0 through its endpoint and checks the replayed live-ID hash against
the frozen plan at every batch. It evaluates queries only in its
assigned range. A window can start without a predecessor job or
archive. The remaining five submissions use independent PBS jobs.
Existing release stages and per-window admission gates still apply.

After W3 completes, compare each consecutive pair of windows within
each arm at the earlier window's final batch, using that batch's
record in the later window's prefix replay. Include the accepted
0–8 window. Verify each input archive before reading its batch
records. Compare the recorded model and preparation digests,
allocated bucket count and bucket populations, live-ID hash,
and recorded trigger and maintenance history through that batch.
Use per-bucket membership hashes only where the archive records
them. Identify unlogged fields explicitly and report identical,
differing or unavailable for each boundary, with the differing
fields listed. This check is descriptive, in the spirit of Qdrant
A8.3's separate W3 panel replays. Divergent MLP states are reported
as replay variability, with training nondeterminism a possible
explanation. The comparison adds no acceptance threshold and
changes no frozen estimand or completeness rule.

Recorded locally at `2026-11-30T16:18:49+01:00`.
