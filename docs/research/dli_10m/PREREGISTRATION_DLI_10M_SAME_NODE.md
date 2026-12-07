# Preregistration for the 10.12M PostgreSQL same-node comparison

Written 27 November 2026 before data collection. This is independent of R3
and the earlier cross-engine temporal quality study. Submission requires
independent acceptance of all six frozen R3 Insert-only windows and an updated
resource projection that fits the standing limits. Current decision: hold
submission. No run with this protocol has started.

## Question and fixed comparison

On the final 10,120,191-row SISAP23 Float16 corpus, estimate the same-node
search and build trade-offs of temporal E1 versus pgvector IVFFlat, default
HNSW (m=16, ef_construction=64), and small HNSW (m=4, ef_construction=64).
Use one PostgreSQL release and one checksummed extension release without
debug hooks. Pin the exact driver revision, inputs, binary and immutable
stage before submission. E1 follows the prior 5,000-row frozen publication
schedule without retraining on reuse. Controls bulk-build from the full heap
in corpus order using independently created copies with identical live IDs
and stored values. This comparison measures final-snapshot search after
those build policies. The R3 Insert-only jobs answer the incremental control
maintenance question separately.

Use the existing matched 10.12M quality cohorts (32 validation, 256 test,
disjoint), and PostgreSQL forced sequential exact ordering by halfvec cosine
distance then ID across the complete corpus. Verify the ordered E1 exhaustive
known-answer sample and rank-boundary ties. Report R@30 against exact and
official-gold sensitivity separately. Use the corpus hash, query payload
hashes and membership ledger from the existing 10.12M study. Use deterministic
warm-up then fixed seeded query permutations, identical for all arms.
Only time the server query path, separately from traces, exact audit and
preparation. Each arm runs sequentially in its own disposable cluster on
the same node and local SSD, in fixed order E1, IVFFlat, default HNSW, small
HNSW. This design uses warm-up to reduce transient cache dependence and
retains order and cgroup/I/O observations as limitations. It takes no
cross-host latency ratios.

- E1 budgets: 10K, 20K, 40K, 57K, 80K, 113K, 160K, 226K, 320K and 640K.
- IVFFlat: 3,182 lists (ceil sqrt of the corpus size), fixed after build.
  Probes 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 and 1024.
- Both HNSW arms: ef_search 30, 40, 60, 80, 120, 200, 400, 800 and 1000.
  Disable pgvector iterative scanning and validate named scans and distinct
  live returned IDs. Disable parallel maintenance for every arm for the
  primary build comparison. Report any failed resource or quality gates.

Report raw curves, Pareto frontiers and matched mean Recall@30 at 0.90 and
0.95. Interpolate only within adjacent bracketing measured settings and
report the lowest actually measured configuration attaining each target.
The cheapest valid point already above target is an upper bound. A target
above the observed frontier is not attained. Use paired query resampling
(10,000, seed 20261121) for recall and matched contrasts. Report attainment
coverage across bootstrap draws alongside percentile intervals. Report
mean, p50/p95/p99 server time, build/load/maintenance time separately, index
and database bytes, WAL generated, node-local scratch high-water mark,
process/cgroup memory, cache observations and I/O. Use actual scoring work
where the engine reports it. IVFFlat probes and HNSW ef_search remain labels.
Require complete checksum manifests, same-node provenance, full cohort and
named plans, stage/binary identity, independent validation and an archived
snapshot for analysis.

## Provisional resource projection

Evidence: accepted Insert-only job 25998622 (elmu1-1, 0–5, 4.96 h and
41.79 GiB peak) plus the existing 10.12M E1 quality run (25859979, 2.17 h
ingestion, 0.39 h quality, 124.7 GiB cgroup peak, 104.7 GiB work directory).
Another E1 ingestion on alfrid2 took 5.0 h. Use 5.0 h as the planning proxy
and 0.39 h for E1 quality. At 325K the last 45K-insert maintenance costs
were 1.826 s IVFFlat, 166.958 s default HNSW, and 53.380 s small HNSW.
Straight scaling by 10,120,191 / 45,000 gives 0.11 h, 10.43 h and 3.33 h.
Those are controls' insertion proxies, not 10M bulk-build measurements.
A log-population multiplier of log(10,120,191)/log(325,000) gives
approximately 13.26 h and 4.24 h for the HNSW proxies. The IVFFlat proxy
uses a much smaller list count than the planned build and cannot establish
a training-time bound. Neither HNSW proxy prices graph spill.

Combined E1 plus stressed HNSW proxies already total 22.88 h before
IVFFlat training, exact audit, control sweeps, data movement and validation.
With 20% contingency this becomes 27.46 h before those costs. The current
evidence does not demonstrate a 24 h fit. Do not reduce cohorts, change arms
or split the same-node comparison to fit the request without authorization.
Recalculate after later frozen windows and document the decision.

Linear index estimates from the 325K relation sizes are 41.5 GiB E1,
15.5 GiB IVFFlat and 19.2 GiB for each HNSW. Historical E1 was 37.4 GiB.
These are rough disk estimates; IVFFlat's larger list count and graph
overhead change them. Sequential arms avoid four simultaneous heaps.
Budget 8 AMD CPUs, 192 GiB RAM, 400 GiB local SSD and at most 24 h. Track
retained WAL and temporary bytes separately from generated WAL, preflight
actual free space, and cap maintenance memory before the run. No verified
bound on graph build spill or peak memory is available. A passed R3 result
is necessary but insufficient to release the 10.12M job.
