# PostgreSQL review of the CLI shared specification

28 November 2026. Draft for author and peer agreement. No benchmark
data or preregistration freeze. Reviewed Qdrant commit
`cfa345383dc06c821b1cacc6baf9050292c4602d`.

| Verified input | SHA-256 |
|---|---|
| `research/dli/cli/CLI_SHARED_SPEC.md` | `083c2598dbc18afc8560ba4ced2dbe2d4f131e55f67f553d26af8f4d8898b73f` |
| `research/dli/cli/CLI_QDRANT_DESIGN.md` | `a9d9aa4c621851ba14959fcbaf0a2d02d603469b6130bbe666cdcd7b7c83023b` |
| Supplied `CLI_AUDIT_AND_READING_GUIDE.md`, 23 November, local author snapshot | `39a9e424d37cfeaa253aac1169c716838ee547aec105e8916b88679f1ef9d93f` |
| Supplied `CLI.pdf`, Masaryk University 2026 thesis | `0095221e4b08dea1905d1c5e206db16558b7718fa429f37bb9bc33cc080d4f00` |
| Supplied `cli.zip`, reference distribution | `8ebfc9a591f7b809f46fc2fb9fe82632360ec05b51ad8fa0e8c8869d210df2b2` |

The local author files and thesis archive have no supplied Git revision.
Their hashes identify the exact copies reviewed. The design note pins
the engine and source-archive files used below.

## Preamble — ACCEPT

Use the thesis where the implementation differs. Use `cli_ablation`
for deterministic reference behavior where it agrees with the thesis
and the accepted shared specification. The author chose in-index
mutability and exactly one alternative trigger, CLI-I.

## §1. Index — AMEND

Replace **The metric** and **Scoring** bullets. Keep the shape and
whole-bucket rules.

> **The metric.** Route a cosine-normalized Float16 representation
> widened to Float32. Pin each engine's normalization and conversion
> path. PostgreSQL keeps source halfvec in the heap, normalizes for
> routing and uses exact stored-halfvec cosine for scoring. Qdrant
> routes its stored normalized Float16 values. Each engine computes
> exact evaluation gold over its own stored representation.
>
> **Scoring.** Resolve visibility before consuming the candidate
> budget and before scoring. Process all visible members of a chosen
> bucket, then check the soft minimum. Return the top k and use the
> agreed stable point-ID tie rule for evaluation. If every bucket is
> exhausted before the minimum, return the available results and
> disclose the actual count. Router logits, physical posting slots
> and visibility probes are separate counters.

**Reason.** PostgreSQL index TIDs can point to invisible versions and
its current DLI scoring trace is generated before executor visibility.
CLI must count actual live vectors scored, while exposing the extra
heap work and keeping cosine gold reproducible.

## §2. Build — AMEND

Replace steps **1, 2 and 6**. Preserve spherical k-means and the stated
optimizer settings in the other steps.

> 1. Compute B = max(2, floor(2 × |D_init| / b_max)) with one integer
>    division after multiplication. Require positive b_max and a
>    nonempty build population.
> 2. Compute S = min(|D_init|, floor(B × b_max / 10)). Draw S
>    different point IDs uniformly from canonical input order. If
>    S < B or S = |D_init|, reject that build configuration before
>    training because clustering or the required holdout is invalid.
> 6. On the unselected initial points, compute the arithmetic mean
>    of per-vector softmax entropies, in bits, from the initial
>    router. Save this fixed H_init with the initial publication.

**Reason.** The thesis floors the whole quotient. The holdout and
clustering lower bound must be explicit for small gate fixtures. A
fixture cannot silently change the estimator to make it runnable.

## §3. Operations — AMEND

Replace **Update**, **Delete**, **Empty buckets** and **All counts**.

> **Update and delete.** Qdrant resolves logical IDs using its id
> tracker. PostgreSQL indexes heap versions by TID and leaves
> visibility to the query snapshot; a vector-changing update
> creates a new indexed version. HOT is allowed only when PostgreSQL
> establishes the index key is unchanged. A heap DELETE hides that
> version from applicable snapshots. Index VACUUM marks a posting
> removable only on its table-AM TID callback.
>
> **Counts and bucket retirement.** All search budget and maintenance
> decisions use snapshot-visible point counts. Track retained
> physical postings and tombstones separately. Remove an empty
> bucket and its output row at successful maintenance once no
> retained posting in that bucket can still be visible to an older
> snapshot. For the first PostgreSQL version, defer the publication
> when any unpruned, invisible posting prevents this precondition.
> A controlled benchmark records and stops on unresolved cleanup
> instead of dropping such TIDs. If the whole index has no live
> points, report an idle empty state using the last routing shape
> until a later nonempty maintenance. Report deferred removals.

**Reason.** A non-tombstoned posting is physical evidence. A rebuild
must preserve a version any existing snapshot can still see. The
initial LMI1 format requires at least one output row. Empty-index
behavior and the deferral rule need shared approval.

## §4. Maintenance — AMEND

Replace the cadence text and §4.1 first bullet. Replace the stated
steps of §4.2 and §4.3 below.

> **Cadence and visibility.** Evaluate once after every committed
> plan batch, after that batch's scheduled inserts and deletes and
> before overflow handling or the query sweep. Record the inserted
> payload for entropy and the post-batch live census for size and
> growth. An empty insert set has no entropy observation. Evaluate
> growth and lazy removal even for a delete-only batch. PostgreSQL
> uses a separate MVCC-safe cleanup phase. Accept a completed no-op,
> or one committed maintenance publication. A stale prepared input
> requires replanning; a blocked cleanup or failed publication
> cannot be used as a completed benchmark snapshot.
>
> **§4.1 signals.** Entropy fires only when the nonempty inserted
> batch's mean pre-maintenance router entropy in bits is strictly
> greater than H_init + 0.3. Growth fires only when the allocated
> pre-maintenance bucket count exceeds ten times B_last. Record
> both reason flags and select at most one path.

> **§4.2 steps 1 and 3–5.** Process overflowing buckets in ascending
> stable ID. For n > b_max use k = ceil(n / b_max), sample
> min(n, 100 × k) without replacement, and label using spherical
> k-means. Keep the parent bucket ID and row; append k−1 stable
> IDs with its output weights and bias. Train on sampled labelled
> rows plus replay from non-affected nonempty buckets. Allocate
> replay quotas as evenly as possible; give the first remainder
> slots to ascending IDs and redistribute unused quota in that
> order until the target or eligible population is exhausted.
> Sample without replacement within each bucket. Fine-tune from
> current weights with fresh Adam (1e−3, batch 256, 20 epochs).
> Reinsert affected points by argmax over the full new router.
> Preserve all untouched assignments, even when an affected point
> enters a previously untouched bucket. Remove eligible empties
> under §3. Report residual overflow for the next batch.

> **§4.3 steps 1–4.** From the allocated pre-maintenance buckets
> choose k = max(1, floor(B/2)) largest nonempty buckets, capped by
> the nonempty count. Break a size tie by lower stable ID for
> largest and smallest selection. B1 is their pooled vectors.
> Let μ be the mathematical median of nonempty sizes, averaging
> the two middle values for even length. Compute k₂ =
> ceil(sum of B1 bucket populations / μ); add up to max(0, k₂−k)
> smallest remaining nonempty buckets, then union every bucket
> above b_max. If there is no nonempty pool, use the idle §3 rule.
> Use ceil(2n / b_max) clusters for n pooled live vectors, and
> sample min(n, 100 × cluster count) without replacement. Label with
> spherical k-means and use one pinned iteration count for both
> engines. Assign cluster labels to selected stable IDs in
> ascending order, then to new IDs. Keep reused output rows; each
> newly allocated output row and bias copy the pre-maintenance
> argmax donor of that new cluster's k-means centroid.
> Fine-tune, reinsert and remove eligible empties as in §4.2.
> Reset B_last only after successful recluster publication, to
> the final allocated bucket count, as in §4.3 step 5.

**Reason.** Cadence is feasible across an explicit benchmark boundary
with a short snapshot export, training outside PostgreSQL and an
atomic commit under locks. The thesis §3.5 numerator is the number
of **vectors**, not bucket cardinality; its median is over nonempty
buckets. `cli_ablation` uses a lower median for even sizes and uses
sample means as the donor-centroid proxy. The proposed conventional
median, true centroid, tie rule, replay redistribution and pooled
sample cap make underspecified edges reproducible. These are shared
design choices for author and peer approval. If a configuration
requires more clusters than sampled vectors, reject it before
training as under §2.

## §5. CLI-I — AMEND

Replace **The change** and **When it is evaluated**. Keep the
structural expectations and zero-firing characterization.

> Replace entropy with the exact integer test
> max_live × allocated_buckets × 1000 ≥ 8000 × total_live.
> Evaluate after the batch's committed mutations and before splitting
> or empty-bucket removal. Include every allocated bucket, including
> empties. If total_live = 0, do not fire imbalance. Growth and all
> other rules remain unchanged. Use overflow-safe integer arithmetic.

**Reason.** This implements the author's frozen Q5 variant in a flat
index. It fixes the census boundary and defines the empty denominator.

## §6. Parameter freeze — AMEND

Replace the **R** and **Seeds** bullets. Keep the stated selection
pilot, candidate sizes and final-benchmark budget grid as draft.

> **Replay size.** Propose R = floor(|D_init| / 20), with realized
> replay count capped by the eligible non-affected population.
> **Seeds.** Base seed 42. Before freeze pin the exact stream and
> ordering for sampling, initial weights, clustering and shuffling,
> including the stable bucket IDs and per-batch phase identifiers.
> Record trainer/library versions and thread counts. Require
> determinism on a fixed pinned runtime. Use deterministic-part
> agreement and a frozen tolerance for numerical cross-engine checks.

**Reason.** This preserves the proposed replay scale while making its
rounding and infeasible cases auditable. Seed 42 by itself does not
fix sample order, CPU reductions or backend library behavior.

## §7. Batch record — AMEND

Retain all four shared groups. Replace **Correctness** and append
**Engine diagnostics**.

> **Correctness.** On the published batch snapshot, reconcile every
> visible ID with exactly one bucket and each reassigned point with
> its new-router argmax. Verify untouched assignments and the
> live-count totals independently. Compare exhaustive coverage and
> returned IDs with the stored-representation exact oracle, using
> the frozen tie classification.
>
> **Engine diagnostics.** Record router version/digest, publication
> outcome, per-batch counters and realized sampling seeds/hashes.
> PostgreSQL records physical slots, invisible postings, tombstones,
> heap visibility probes, WAL bytes and prepare/revalidation/commit
> durations when measurable. Publish comparable vectors scored
> separately. Keep job-level and per-query latency scoped to each
> engine and verified plan.

**Reason.** Membership, exact coverage and work are different checks.
Physical retention and locking can explain cost even when logical
membership and recall agree.

## PostgreSQL choices requiring approval

The proposed implementation mutates bucket inserts in place within
one relation. Maintenance writes unreachable replacements for the
affected bucket chains and new LMI1 model pages, then swaps one
transactional selector. Existing LMI1 pages can store larger or
smaller payloads under their checked bounds. They cannot safely
resize an active model in place. PostgreSQL uses Generic WAL for
index page images and ordinary WAL for the selector transaction,
with a synchronous commit. Searches hold an index AccessShareLock;
inserts hold their ordinary RowExclusiveLock and bucket content locks;
maintenance commits under heap ShareLock and index AccessExclusiveLock.
Searches bind one graph. The trainer runs out of process on pinned
inputs and current weights with no database locks held during training.

Approve the publication/deferral model and the shared §4 conventions
before native implementation or freeze. The separate design note
states the detailed locks, recovery contract and gates.
