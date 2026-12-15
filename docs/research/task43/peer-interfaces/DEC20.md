# Proposed primary exchange, 13 December 2026

For author review by 20 December. No primary collection until separate scientific
freeze, signed-off field mapping, capacity decision and submission authorization.
Use sealed 26336463. Apply the numeric comparison and checksum conventions in DEC16.md.

Each input list has study,complete,not_admitted,runs. Rejections have job,reason,
replacement_job (nullable). Every run has job,dir,sha256sums_sha256,build,source_commit,
dataset,dimension,metric,workload,seed,arm,S,panel,batches,queries,plan_sha256,
panel_sha256,gold_sha256,grid,cleanup,cluster,cpu. Use string identifiers, integer
dimension, seed and S, ascending integer grid, half-open lo:hi intervals, hex SHA-256.
Each archive has SHA256SUMS, rows.jsonl and batches.jsonl. Pin the input list digest.
Rows carry batch,query,budget,k_eff,recall30_g1 (integer hits),scored_total,
index_scored,rerank_scored,elapsed_ns. Distributed rows add client_elapsed_ns,
shard_scored (S integers). Use wall-clock client latency for distributed, server
latency for local. Batch records carry batch,replay_only,live_sha256,maintenance_seconds,
control_vacuum_s (null if inapplicable),rebuild (boolean). Require query coverage
exactly once for every evaluated budget. Ignore replay. Validate identity against
the frozen plan and hardware against the scheduler. No partial release.

Output keys study,inputs_sha256,seed,resamples,per_arm,comparisons,excluded_k0,
unavailable. Use DEC16 per_arm values and comparison statistics including
decision_before_bound_rule for attained confirmatory rows. Series keys are
dataset/workload/seed/panel/S/arm. Comparison keys add dataset,seed,panel,S_X,S_Y
to family,family_size,X,Y,workload,metric. No set alias. unavailable records
dataset,workload,arm,reason. Include W3 seed replication in a separate replication
array of {dataset,panel,X,Y,metric,decisions,replicated} ordered by seed.
Freeze family tables, search grids and exact replication criteria with each study.

* A14.3 uses W1 CLI and C-CLI at S=1,2,4. Require the same cluster and processor
  model and matched HNSW at S=2,4 for latency. Keep unmatched latency descriptive.
* W3 uses mq, ids, ood at 20261201 and 20261205, batches [0,20).
  W4 and W5 use test at 20261201, [1,21), baseline separate and descriptive.
* A9 uses W1 and W2 at 20261206. Preserve all seven datasets, five cosine eligible.
  AG News and Llama remain unavailable pending native metric decision. Record
  static rebuilds at 0,4,8,12,16,20. Do not treat fixture grids as search settings.

## 15 December — IVFFlat admission update for independent analyzers

See the [author amendment](../primary/IVFFLAT_EMPTY_2026-12-15.md).
For the named W4/W5 IVFFlat replacements only, ids=[] is valid with a matching
measured empty record, one IVFFlat trace confirming zero scores, zero executor
scores, zero total work, k_eff=30 and zero hits. Keep the row and its latency.
Separate warm-ups and check counts by batch and probes. Reject every other empty
reply. Exhaustive gates, estimators, families and grids remain unchanged.

## 15 December — S-LMI empty replies and output details

See the [analysis note](../primary/ANALYSIS_NOTE_2026-12-15.md). For arms slmi and slmi4,
ids=[] is valid when index, executor, delta and total work are all zero. Keep the
query with recall 0 and its time. This supersedes "Reject every other empty reply"
above for these two arms only. The note also fixes study names, family labels, the
replication rule and the diagnostic fields.
