# Imbalance-triggered retraining on an independent Shift stream

Protocol recorded 26 November 2026 before generating the new Shift plan
or looking at any query outcomes from it. This is a separate experiment.
The completed R3 stream supplied motivation and the choice of threshold.
Its queries and snapshots are excluded from the new evaluation.

## Question and decision

Can a selective retraining rule recover at least half of the recall
benefit of always retraining while using at most half of its trainer
walltime? Compare E1, E1R and the threshold policy on identical inserts,
queries, and native publication boundaries. The primary report gives
each arm's fixed-budget recall, realized work and fit cost independently.

The practical decision requires all of the following:

1. The lower bound of the paired 95% interval for the trigger's recall
   gain over E1 is above zero. The point estimate recovers at least half
   of the E1R gain. If E1R minus E1 is nonpositive, report that recovery
   is undefined and the practical criterion is unmet.
2. The trigger's sum of trainer walltime is at most 50% of E1R on the
   same job. Include all first-model fits and report their time separately.
   Also report census overhead, counts, and total maintenance time so
   that a training saving cannot hide a costly decision path.
3. The operational follow-up separately checks whether training decisions
   meet publication and backlog bounds under sustained writes. A
   sequential quality replay supplies no conclusion about this gate.

## Input and primary comparison

Use the next 1,000,000 source vectors (global rows 1,000,001–2,000,000,
inclusive) of the pinned SISAP23 Float16 corpus, disjoint from the
completed R3 plan's source rows. The planner assigns contiguous local
IDs 1–1,000,000 to this slice. Record both the source range and its hash.
Use the pinned Phase 3 Shift planner with seed 20261127, 20 snapshots,
1,000 MQ test and 32 MQ validation queries per snapshot. The MQ panels
come from the held-out rows of this fresh source slice. Pin the planner,
runtime, generated plans and Float64 exact gold before running any arm.
Assert disjoint test and validation IDs and verify source, plan and live
ID digests in each arm. A short smoke on a disjoint development fixture
can qualify the runner, with separate labels and no policy retuning.

Use the same native PostgreSQL release for all three arms. Keep query
capture on the original pgvector stored halfvec cosine path and the
same actual named DLI plans. Use the existing stored-value exact/full
checks, ID tie handling and zero-fallback accounting from R3. E1 and
E1R are reference policies. Keep scan budget, packing, allocator,
training seed convention, storage options and worker mode identical.
Use the original locked publication path in the quality study so
scheduler behavior and stale-retry handling do not change across arms.
No timing comparison between hosts or between different capture
boundaries. If separate PBS windows are needed, keep all three arms in
each job and replay the entire prefix on each window.

Primary estimand is the equal-batch mean paired Recall@30 difference
at 50K nominal budget on MQ test, using 10,000 paired bootstrap
resamples with seed 20261127. Report the trigger–E1, E1R–E1 and
trigger–E1R contrasts and the sensitivity interval that resamples
shared query IDs jointly across batches. The recovery fraction is
(trigger − E1) / (E1R − E1). Report the two differences as well as the
fraction. Report per-batch recall, vectors scored, and the measured
curves for the R3 1K–320K grid. Report 90%-recall work using the first
measured crossing, with unreachable targets kept explicit.

## Frozen trigger

At a normal publication boundary, compute the destination using the
same geometric capacities as the native scheduler. Train as usual
when the destination is empty. For an occupied destination at level 2
or deeper, retrain if its current largest live bucket divided by the
mean live bucket size across **all allocated buckets** is at least
**8.0**. Otherwise reuse. Lower occupied levels always reuse. Read the
census from the serving generation before compaction. This lagged
signal uses the current partition, so it does not need to score the
incoming vectors before deciding. It can miss the first harmful merge.
The trigger cannot consult queries, planned future inserts or gold.

The first Shift replay motivated 8.0 because reuse reached 14.15 while
E1R was near 2 at the largest observed imbalance. The threshold is a
hypothesis for the new stream, not an estimate of an optimum. Log the
pre-publish generation, destination, count and maximum, the decision
and the actual publication's destination and reuse flag. Fail if the
native publication disagrees with the predicted destination. The
quality driver owns the only write connection. A later concurrent
worker would need an atomic source recheck to prevent stale decisions.

## Operational follow-up

On one node, repeat a common paced insert schedule with E1 and the
trigger, alternating arm order across repetitions with fresh databases.
Choose the pace before comparing the arms by replaying E1 for a short
resource-calibration interval on a separate development fixture.
Use the same rate thereafter. Record writer p50/p95/p99, time from
crossing the publication threshold to commit of the new generation,
peak ready backlog, final backlog after writes stop, and per-attempt
export and trainer time. Run each arm for 30 minutes followed by a
drain capped at five minutes. The operational gate requires no
unrecovered backlog after drain, no correctness failure, median
publication delay at most 2× E1, and writer p99 at most 2× E1. Report
the full distributions and any timeout. A short fixture verifies
logging and correctness but does not qualify this gate.

Before any evaluation, authenticate corpus and query provenance,
validate the trigger and native publication agreement on a disposable
fixture, and check resource feasibility. Preserve failed attempts and
all archive hashes. Changes after the first fresh outcome require a
dated amendment and separate exploratory reporting.

## 26 November 2026 pre-data execution amendment

The original protocol was published as 7dedbad, reachable from the
verified GitHub tip 6671888 before this launch. No fresh policy
outcomes existed when these windows were selected. Windows are 0–2,
3–5, 6–8, 9–11, 12–14, 15–17 and 18–19. Each job replays the prefix
from batch zero for all three arms, then measures its designated
snapshots. All 20 snapshots retain equal weight. Obtain cumulative fit
and maintenance time from the full prefix of the final job. Never add
repeated prefix costs from different windows.

The slowest prior five-snapshot, two-arm Shift window took 14 h 29 min.
Scaling the measured interval by 3/5 and by three arms over two, adding
20% and another hour for prefix variability gives about 16.7 h. This
is a planning estimate. The first window will provide a primary
resource check. Request 8 AMD CPUs, 96 GiB RAM, 80 GiB SSD and 24 h,
and count this job against the shared queue cap. The three heaps
coexist but the arms execute serially. The fresh slice is 1.43 GiB.
Pause remaining windows if correctness or the resource check fails.
