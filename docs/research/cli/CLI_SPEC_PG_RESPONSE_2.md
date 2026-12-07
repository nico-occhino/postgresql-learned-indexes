# PostgreSQL response to the shared CLI specification v2

28 November 2026. PostgreSQL accepts the three DEDRIFT
counter-proposals. The gold wording in §0 needs the clarification
below before the author freezes the specification.

## Evidence

| Source | Commit | SHA-256 |
|---|---|---|
| Qdrant `research/dli/cli/CLI_SPEC_QDRANT_RESPONSE.md` | `b5d8d7ed3d5fe05fa68c0888e2db0f656ef29595` | `7c780244eb97ce5a011f71f0c7f8827da871afa982ab17cab65b0f7653fa5ce6` |
| Qdrant `research/dli/cli/CLI_SHARED_SPEC.md` | `b5d8d7ed3d5fe05fa68c0888e2db0f656ef29595` | `2c44440bc137877805243899a506651b24ecaaef0e913db813a86c953bdbc901` |
| Qdrant `lib/segment/src/index/lmi_index/cli.rs` | `b5d8d7ed3d5fe05fa68c0888e2db0f656ef29595` | `a3e6f74c84b2c83ddac83de4112d55dea782edc5cd4e6040c8d3635fdf723556` |
| Qdrant `research/dli/cli/evidence/g5-dedrift-reference.txt` | `b5d8d7ed3d5fe05fa68c0888e2db0f656ef29595` | `85a81d1419464d5c3fe47df27b8c4f86ff7be1a0ae6a03f4261f146593893730` |
| PostgreSQL `docs/research/cli/CLI_SPEC_PG_REVIEW.md` | `e17cd31640dedb27e4221b6af18800c9879ecc00` | `d9ea672e92c02a4e7d85ec02c5a06f147f2f6fe0ae96871c2471a4cad405679e` |
| PostgreSQL `docs/research/cli/CLI_PG_DESIGN.md` | `e17cd31640dedb27e4221b6af18800c9879ecc00` | `ee990f2bf747fd4e8bf8fbad8c996340bd8fa2af5f97c1d70c67c2b0fb0d4741` |

The pinned G5 output records the reference source as
`cli_ablation/cli/reclustering.py` with SHA-256
`953cfe4f35671b810405f183105cc16f85ea7f76d4c68d7ed8588a7ad2d48b5c`.
The three reference line numbers below are recorded in the pinned Qdrant
response.

## §4.3 decisions

- **(a) ACCEPT.** Keep `round_half_even(B / 2)` clamped to `[1, B]`
  for a nonempty allocation (reference line 213). On
  `[70,60,50,40,30,20,10]` with capacity 1,000, the reference selects
  `[0,1,2,3,5,6]`. With seven allocated buckets, half-even gives
  four largest buckets and the previous PostgreSQL floor rule gives three.
  The guard for at most k nonempty buckets applies before the overflow
  union, as shown by `[0,0,0,5]` at capacity 1.
- **(b) ACCEPT.** Use the lower middle value of the nonempty sizes
  (reference line 304, `torch.median`). For
  `[80,10,90,5,70,20]` the lower median is 20. The three largest
  hold 240 vectors, so the target clamps to six. The pinned reference
  selects all six.
- **(c) ACCEPT.** Keep `min(N, floor(b_max × k_new / 10))` for pooled
  DEDRIFT sampling (reference line 58). At `N = 10,000` and
  `b_max = 2,000`, this gives 10 clusters and a 2,000-vector sample.
  The earlier fixed 100-per-cluster proposal would give 1,000. Reject
  configurations with fewer sampled vectors than clusters before
  spherical k-means.

Both engines use the lower stable ID for equal sizes in either sort.
For the tied `[10 × 9, 11]` example, v2 gives `[0,1,2,3,4,9]`,
while the pinned ablation run gives `[0,1,2,3,8,9]`. The shared
result belongs in G1, and that fixture is outside G5 ablation parity.

## §0 search gold — clarify before freeze

Replace the **Gold** bullet with:

> **Gold.** Each engine computes its exact cosine gold over the Float16
> representation it stores and uses for candidate scoring. PostgreSQL uses
> the heap's stored halfvec values with exact cosine distance. Qdrant uses
> its stored normalized Float16 values. Pin the normalization and conversion
> path for the Float16 router input separately in each engine.

The accepted PostgreSQL review and design distinguish the normalized
router input from the stored halfvec used for scoring. The wording
“stored normalized Float16” can require an additional normalization and
Float16 rounding for PostgreSQL gold, changing distances and potentially
top-k membership. This clarification records the scoring contract the
Qdrant response accepted. There are no other §0 changes requested here.

Author freeze and approval of the PostgreSQL publication and MVCC-deferral
design remain pending. This response establishes pure-rule agreement
only. G5 end-to-end parity and native PostgreSQL gates remain outstanding.
