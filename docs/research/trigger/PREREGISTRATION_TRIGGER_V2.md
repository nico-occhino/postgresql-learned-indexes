# Trigger V2 — draft for author and peer agreement

28 November 2026. **Draft only.** The frozen S2 result stands. PostgreSQL
recovered 39.4% of E1R's recall gain, below the 50% rule. Qdrant's
reciprocal S2 analysis reports 21.3%, also below its rule. V2 changes
how a policy is selected before exposing the independent test stream.

Qdrant's read-only uniform status at
`5850fdbd44a1eb19ba61728e04b0cd19a07e7b84` records V2 as skipped.
No shared V2 plan is published there. The contract below is a proposal
for both engines. It needs an explicit peer decision and author freeze
before generation of primary results. No threshold has been selected.

## Input and split proposal

Use the pinned Phase 3 Shift planner and canonical SISAP23 Float16
source. The proposed selection stream is global rows 2,000,001–3,000,000
with seed 20261129. The proposed test stream is rows 3,000,001–4,000,000
with seed 20261130. Generate independent 20-snapshot streams with identical
plan, queries and live sets for both engines. Their source ranges are
disjoint from S1/S2 and each other. Pin source slice, planner, inputs,
plans and resulting query payloads by SHA-256 and record source revision.
Planner IDs are one-based within each slice. Each engine uses exact cosine
gold on its own stored Float16 representation and applies the frozen
boundary tie rule. Preserve the raw-source sensitivity separately.

Use **MQ validation (32 queries per snapshot)** on the selection stream.
Use **MQ test (1,000 per snapshot)** on the independent test stream.
Freeze both stream identities, code, tie handling and the selection rule
before exposing selection scores. Select and publish one threshold
before reading test scores. Keep test IDs and outputs out of selection.

## Rules, selection and final report

Keep E1 and E1R as endpoints. At each publication of an occupied target
at level ≥2, measure max live bucket size divided by mean live bucket
size including empty buckets. The four candidates use thresholds
`{4, 6, 8, 10}` and retrain on equality. Apply the same routing, budget
grid and publication rules within each engine. No alternative signal is
proposed for this draft. Use the original nominal 50K recall endpoint
and measured work at R@30 = 0.90 from the shared 1K–320K grid.

On the selection stream, compute equal-batch recall gain over E1 and
divide by E1R's gain within each engine. Compute trainer-walltime share
relative to E1R from the same node and use each engine's E1R denominator.
Among candidates with defined positive gain in both engines and trainer
share ≤0.50 in both, maximize the **smaller** of the two recovery
fractions. Break ties by the lower maximum trainer share, then the higher
threshold. If either E1R gain is nonpositive or no candidate qualifies,
record no selectable policy and stop before the test. Use unrounded
values. Publish the chosen policy, all candidate scores and the audit
hashes before releasing the held-out run.

The test runs E1, the selected threshold and E1R. Report paired
10,000-resample CIs for recall differences, recovery and trainer-work
trade-offs. Keep the V1 reference requirements of 50% recovery, no more
than 50% trainer walltime, and a positive lower recall-gain bound.
Report each engine's verdict separately. The validation frontier
includes all four thresholds; the test frontier contains only the
selected rule and two controls. Report actual scored work, trainer
walltime, fit counts and decision census time. Keep synchronized
publication duration distinct from ready-to-publication delay.
Use the final full-prefix job for cost and deduplicate earlier replay
prefixes. Never refit thresholds on the test results.

## Planning envelope

The accepted PostgreSQL S2 jobs used 8 CPUs, 96 GiB RAM and requested
80 GiB SSD. The slowest measured window was 08:36:23 for a three-batch
window with three arms and a full prefix. A conservative envelope for
six arms is twice that walltime plus 25%, **21.52 h per three-batch
selection window**. Selection measures only the 32-query validation
panel, but the envelope gives no query-time discount. For the three-arm
test the analogous envelope is **10.76 h per three-batch window**.
Use at most three measured snapshots per job with full prefixes,
pin host class and keep arms paired on one node. Reserve at most 8 CPUs
and 192 GiB RAM; start with a measured scratch estimate and require
≤400 GiB. Six treatment heaps and a lower threshold may change fitting
and resource costs. Treat these numbers as scheduling estimates.
Prove the peak resource envelope with a small fixture before admission.

Qdrant reported 5 h 38 min for its three-arm S1 job. That does not
bound its V2 resources. Apply the same treatment and query protocol
and verify its job envelope separately before submission. All proposed
resources and grids require author freeze. No V2 jobs were submitted.

## Evidence pins

- PostgreSQL S2 results and archive hashes are in
  [DLI_IMBALANCE_TRIGGER_RESULTS.md](../DLI_IMBALANCE_TRIGGER_RESULTS.md).
- Qdrant `research/dli/uniform/RESULTS_Q5.md` at the revision above,
  SHA-256 `74d250c04b4496c92d4b99e92a0b1505b488c1109b4721717a06052a560561a9`.
- Qdrant `research/dli/uniform/STATUS.md` at the same revision,
  SHA-256 `d75e36963821b81493ed5ce375c0ba5f3c620a2b557aa64cf8eb13f6c4cf77ce`.
