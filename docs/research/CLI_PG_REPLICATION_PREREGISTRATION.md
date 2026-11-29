# PostgreSQL CLI final-benchmark replication extension

**Draft, 28 November 2026.** Target-platform calibration is
complete, and all three capacity choices are pinned. The author
must approve the job partition before this can be marked ready
for freeze. No PostgreSQL CLI selection pilot, primary run, or
test-panel inspection is authorized
by this document. The shared CLI algorithm is frozen. This
PostgreSQL protocol, the release and the cluster submission remain
separate decisions.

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
mutation and query artifacts for both plan seeds **20261201** and
**20261205**. Treat seed 20261205 as replication of 20261201.

| Workload | All snapshots to collect | Batches used for mean contrasts | Test panels |
|---|---|---|---|
| W1 Insert-only | 0–20 | 1–20 | `test`, 1,000 queries |
| W2 Constant-R, random deletion | 0–20 | 1–20 | `test`, 1,000 queries |
| W3 Shift | 0–19 | 0–19 | `mq`, `ids`, `ood`, 1,000 each per snapshot |

Uniform panels reuse the parent panel seed 20261203, including
between plan seeds. W3 uses the matching per-plan holdouts and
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
40K, 50K, 56K, 80K, 113K, 160K, 226K and 320K. The 2M
setting is a correctness control and is excluded from fitted
work/recall results. Count vectors actually scored after resolving
visibility, including whole-bucket overshoot. Each row stores the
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
- **Paired inference.** For each seed and workload/panel use
  10,000 batch-stratified query bootstrap resamples with seed
  20261204. Within each batch, keep query pairing across arms,
  grids and engines, and equally weight included batches.
  Recompute the grid means and crossings per draw on the
  original jointly attained batch set. Disclose draws that
  cannot bracket a fixed estimand. Report mean W of CLI-I divided
  by mean W of CLI, plus the paired difference in R@30 at 50K.
  Report 95% percentile intervals, joint attainment share and
  the share of valid bootstrap draws. Ratios with fewer than
  80% jointly attained batches are descriptive. Run seed
  20261205 separately and report agreement or disagreement.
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
results on both seeds.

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
   (batch, panel, query, arm, budget) row, and 1,000 evenly spaced
   stored-vector read-backs at first and last snapshots per arm
   against corpus bits. Exhaustive-budget G1 mean recall must be
   at least 0.999 for every batch and panel. Require monotone
   work per query along the grid and exact no-fallback plan
   evidence. Record first failure and preserve that archive.
   A failed scientific gate stops the affected workload. No
   silent retries or data-dependent design changes.
6. **Publish evidence.** Copy immutable artifacts under
   `Research-Results/<run>`. Verify `SHA256SUMS` against the copied
   files before analysis. Keep failed and negative results, record
   code/run identifiers and record verifier commands.

## 6. Staging and provisional time projections

Job partitioning remains an author decision. The target-node
calibration passed. The [slower-host readiness projection](CLI_PG_REPLICATION_READINESS.md#projection-for-slower-eligible-hosts)
uses Qdrant A7's host and live-set lesson, the 2× slowdown scenario,
and a separate 1.5× request margin. Full-workload requests are
84 h for W1, 38 h for W2 and 215 h / 211 h for W3 under the two
seeds. W3 remains binding. The previous 54-job calibration-node
estimate is historical.

The [proposed partition](CLI_PG_REPLICATION_READINESS.md#proposed-submission-plan-and-deadline)
fits the 24-hour request limit in the planning model, with 123 jobs
and 17,784 requested CPU-hours at eight CPUs per job. Every job
replays the full prefix through its final batch and evaluates only
its assigned window. The author must approve the partition and
the window runner must pass independent validation before this
draft is ready for freeze. No submissions or extensions are
authorized by this document.

The staging wrapper
[`stage_replication.sh`](../../native/cli/experiments/stage_replication.sh)
verifies the advertised remote commit, archives pushed source,
writes `inputs.sha256` and `STAGE.sha256`, and makes the stage
read-only. [`run_replication.pbs`](../../native/cli/experiments/run_replication.pbs)
verifies it before and after copying to scratch and archives
`SHA256SUMS` with a terminal marker. It invokes the primary driver
and independent validator from the committed source. The actual
release runtime receipt and admitted primary stage inputs remain
pending. The launcher refuses a draft protocol, an unresolved
selection, and a job manifest outside the registered arms, seeds
and workloads. No draft stage contains benchmark panels or a
submission command.

The draft packaging wrapper was verified against an advertised
commit in a disposable local Git repository. A valid package
passed `--check-stage`, the launcher refused the draft before
invoking its marker driver, the failure archive checksums passed,
and a tampered `job.json` failed checksum verification. These
tests used synthetic metadata and no benchmark inputs.
