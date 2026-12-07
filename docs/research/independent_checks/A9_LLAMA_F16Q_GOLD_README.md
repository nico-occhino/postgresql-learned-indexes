# A9.6b Llama Float16-query gold

The frozen G1 gold remains primary. This variant covers only the test panels
of `llama-128-ip-W1` and `llama-128-ip-W2`, with 21 batches and 1,000
queries per batch. Only plan and corpus inputs were opened.
[Qdrant A9.6b at d2ba38edd](https://github.com/nico-occhino/qdrant/blob/d2ba38eddaf4cb1d1ecf810a2e58bedccb473e61/research/dli/final_benchmark/PREREGISTRATION.md#L975)

The [generator](../build_a9_llama_f16q_gold.py) rounds each Dot query to
IEEE Float16 and widens both operands for Float64 dot products. It uses
`ε = 128 · 2^-24 · ‖q‖ · M` on the rounded query, with `M` pinned by the
original plan. Scores descend with lower-ID tie breaks. The tie list
includes all live IDs with score at least `s30 − ε`.

Run with Python 3.11+ and NumPy. The accepted run used NumPy 1.26.4.
`A9_ROOT` contains the existing `plans/` and `data/`.

```bash
OPENBLAS_NUM_THREADS=2 python docs/research/build_a9_llama_f16q_gold.py \
  "$A9_ROOT" verification.json
```

The two variant manifests live under `a9-20261130/plans-f16q/`. Their
relative gold filenames now resolve within that tree. Each manifest
preserves the original metadata, updates every changed file hash, and
adds `gold_variant: f16_query`. The original `stored_gold_rule`,
`vibe_check` and `tie_max` are carried over as source metadata. Use the
variant's CSR offsets or the verification JSON for its actual tie
lengths. The manifest's own SHA-256 is recorded externally. The generator
refuses an existing destination and publishes the completed tree
read-only with mode `0500` for directories and `0400` for files.

| Workload | Original plan.json SHA-256 | Variant plan.json SHA-256 |
|---|---|---|
| W1 | `99d7c49884f105e29d57928d36ceaa483aa7b015a28c02955d033644c9a0c4c6` | `f9f655ae8f55e3061200a1a3d41040efbd9c2de25d65abb554ed95e47b598468` |
| W2 | `b1893151e570c64e6e1eb94adc654d091308364cce848e91fbc94e334e8a5b69` | `94d7d21f05cd784920346dfc0151e06849ffc75b76759b6f4a9f5fb09cd05fec` |

[Verification JSON](../A9_LLAMA_F16Q_GOLD_VERIFICATION.json) contains both directions of membership
comparison per batch. For the rounded top 30 against frozen G1, W1 has
806 changed tie sets and 32 outside IDs. W2 has 667 and 42. Every
rounded top-30 ID is inside the new tie set.

The generator passed 605 local full-sort known answers. MetaCentrum
job 26193882 completed the scoring but could not move the read-only
staging directory across parent directories. The destination stayed
absent. After a same-parent rename test, job 26196000 published the
variant from a sibling staging directory and exited 0 in 2:42.
Independent verification checked 592 source and variant file hashes,
all 42 batch counts against the [previous audit](../QDRANT_A9_PLAN_ONLY_ADDENDUM_2026-12-01.json),
22 complete rankings, read-only permissions and unchanged source
metadata.

Stage relative to project storage:
`postgresql-cli-replication-20261129/a9-f16q-gold-retry-20261201.oQuxMf1O`.

| Input or artifact | SHA-256 |
|---|---|
| Qdrant `a9_plan.py` at `d2ba38eddaf4cb1d1ecf810a2e58bedccb473e61` | `11e6e9d85e4f723559284fc8571051b9b3e2657698e4d4806f831211c4498261` |
| Stored Llama Float16 corpus | `a5769169f5d2425641f7d330fbbb6d8aad6e80eb7a9c0368ea2cb0644c66d614` |
| Llama data metadata | `a40696038191c7ae52427c6326a0c6ce96a8c1ecfd1f0872ef4cb94d62cdeeb1` |
| Generator | `a799f64b4280e8d662b85a9f05e065eaccaf7366fa1933e0b3cd7700bc8b784c` |
| Verification JSON | `a51e83840bd433112c8b766167b40bbd886b88ac58d4624ae5b98dd70f7f33d2` |
