# Task 4.3 validation-plan replay

4 December 2026. A plan-only check read the archived A10 validation smoke plans from job 26226878 in place on MetaCentrum. Their plan hashes matched the archived SHA256SUMS: W1 9cb401e1576a94c19524facbef87f524897aa09933d7cabae9ba3c9917fe46d0, W2 c08d7f3783dd1b6722912b8e4b5971ad2fa1a3989e8ba005fa5d28a54cf56375.

The independent replay applied insertions and then deletions, verified every input-file hash and every global live-set count and sorted-u32 little-endian SHA-256, and calculated sorted-u64 little-endian shard hashes under splitmix64(id) modulo S for S=1,2,4. All 21 batches passed for each workload and shard count. The derived [shard ledger](../derived/TASK43_SMOKE_PLAN_SHARDS.json) has SHA-256 8a03670fba19984a50f5207bf0920ae45aa5cdb63920abd0cf32f873fd91d875. It contains only counts and hashes; raw plan files were not copied locally.

The smoke corpus contains 100,000 rows. W1 starts with 10,000 live rows and reaches 100,000 after batch 20; W2 keeps 10,000 live rows throughout. Therefore W2 is a 100K-corpus smoke, not a 100K-live-vector Constant-R stress test. This check validates plan replay and shard membership only: no PostgreSQL writes, query results, inter-node behavior or training were tested, and no new PBS job was submitted.
