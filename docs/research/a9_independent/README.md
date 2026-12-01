# Independent A9 analysis

Written from Qdrant PREREGISTRATION.md at commit
`d9ac1818bb9d960121d41a5ff24989ebcba6ce69`, sections 4–5.3, the pre-data analysis rules following
§10, A2.2, A9.4b, A9.5, A9.6b and A9.6c. No Qdrant analysis
implementation was consulted for this implementation. The preregistration SHA-256 is
`168af265aa6241e10f37a9712e8207962e8fec87a246826b059d846f11d3bd37`.
It has been run
only on synthetic data. A9 run outputs remain unopened.

## Execution and admission

Python 3.11+ and NumPy are required.

```bash
python -m unittest discover -s docs/research/a9_independent -p 'test_*.py' -v
python docs/research/a9_independent/analyze.py manifest.json result.json
```

The [manifest template](manifest.template.json) illustrates the schema.
Replace its placeholder hashes, grid and paths and include file entries
for every batch before use. It intentionally cannot execute as shipped.

The manifest explicitly admits each comparison's dataset, workload,
family, gold variant, plan hash and two arms. Each arm declares
`name`, `gate` (pass or failed), `plan_sha256`, `batches` (0–20),
`query_ids` in canonical matching order, sorted `grid`, optional
`policy`, `panel` (test by default), optional `work_field`
(scored_total by default, scored for CLI), and `files`.

Each file entry gives `path` relative to the manifest, `sha256`,
`kind` (work or timed), and `batch` for native batch-local rows.
CLI rows supply their own batch. Rows use `query`, `budget`,
`set`, integer `recall30_g1` hit counts out of 30, and the declared
work field. Timed rows supply `elapsed_ns`. A CLI elapsed value in a
work row is never used as independently measured latency.

`family_sizes` explicitly declares positive integer values for
A9-A, A9-B and A9-C. Proposed full-schedule counts are 14, 56
(14 cells × 2 baselines × work/latency), and 70 (10 cosine cells ×
7 work comparisons), respectively. These are reviewable readings,
with no automatic shrinking after failed or descriptive cells.

The manifest must contain every scheduled comparison, including failed
arms, and exactly matching panel and plan identities. A gate marked
failed produces a failed-gate result without consuming its rows.
The gate declaration represents independent archive admission. This
script does not establish WAL, runtime oracle or ledger correctness.
Checksum mismatch, missing rows, duplicate rows and nonmonotone scored
work abort analysis. The output path must be new.

For partially unindexed cells the comparison must additionally provide
`plain_tail_fraction_by_batch` from separately admitted topology data.
Labels come from A9.6b. Primary and f16_query comparisons are separate,
each using its own plan hash, with no pooling.

## Readings requiring author agreement before results

These are explicit choices for comparing the two independent
implementations. They do not amend the frozen design.

| Exact preregistration text | Reading used |
|---|---|
| “Bonferroni-adjusted intervals are reported for each family below.” (§5); “up to 14 decisions” (A9.5) | Full scheduled family counts remain fixed, supplied in the manifest. Work and latency each count as decisions in A9-B, consistent with the earlier explicit primary family-B count of 30. A9-C includes all seven A9.4b work comparisons per cosine cell. |
| “if R(DLI-best, E1) ≤ 0.90 and the 95% CI upper bound is < 1” (A9.5) | Family A decisions use the ordinary 95% interval. B/C also use ordinary 95% intervals because §5.2 says “the CI” without specifying adjusted. Both ordinary and Bonferroni intervals are always reported. The author should confirm B/C's decision interval. |
| “where both arms attain. The attainment share is reported.” (§4) | Point R is the ratio of equal-batch means on observed jointly attaining batches. Zero such batches gives null R and “not attained”. No extrapolation. |
| “A ratio with an attainment share below 80% is descriptive.” (§5.3) | Use the 20 registered post-build snapshots as denominator. Missing or failed jobs stay failed gates. |
| “batch-stratified query bootstrap with 10,000 resamples and seed 20261204” (§5) | Keep batches fixed. Independently sample queries within each batch with replacement, and share each draw between arms and all budgets. Recompute mean recall, mean work and crossings per draw. Use NumPy PCG64 and restart that seed for each comparison. |
| “where both arms attain” (§4), with no resample rule | Observed joint batches are fixed. A draw losing attainment at any of them is invalid for work. Valid/invalid draw counts are reported. This avoids changing the batch estimand within a draw. |
| “Latency per batch is the median timed query latency at the first grid point whose full-panel mean G1 recall is ≥ 0.90. That point is held fixed within bootstrap resamples” (pre-data analysis rules) | Bootstrap paired timed-query medians at those observed fixed points. Ratio is mean of batch medians for X over mean for Y. Per-batch p50 and p95 are also retained. Work and latency receive separate decisions. |
| “on work and latency” (A9.5), and “a work-only verdict against HNSW is never reported on its own” (§5.2) | No composite verdict is invented. A9-B always emits both metrics. Missing independently timed rows suppress the work decision as not decidable. A9-C remains work only. |
| “an upper bound on the baseline Y means the true R ≥ the reported R” (A2.2) | Apply the specified direction rule if any included batch is bounded. Both arms bounded means not decidable. Report original decision and bound batches. |
| “the count of supported cells out of those run” (A9.5) | Report scheduled cells run, gate-passing cells and supported cells separately for primary and f16_query. Failed scheduled attempts remain in the run denominator. |
| “CLI-best against DLI-best, HNSW and S-LMI/4” (A9.5); “Family A9-C adds R(CLI, DLI-best), R(CLI, HNSW), R(CLI, S-LMI/4) and R(C-CLI, CLI)” (A9.4b) | Put each contrast explicitly in the manifest, with X as left/numerator. C-CLI contrasts retain their exploratory flag. No CLI arm is added for metric datasets. |
| “computed from these 8 runs with the frozen estimator” (A9.6c) | f16_query rows must come from the separate admitted sensitivity runs, paired within their own variant. Original hit counts cannot be rescored offline. |
| “CI is inside [0.95, 1.05]” (§5.2) | Equivalence includes the endpoints. Better and worse use strict inequalities. Percentiles use NumPy's default linear quantile interpolation. |

## Independent checks

Nine synthetic tests cover first crossing, no attained grid point, a
first-point upper bound and its directional restrictions, exact R=1
with identical arms, an equivalence ratio of 1.02, Family A support,
and manifest parsing with a failed counterpart gate. The core statistical known answers run the full 10,000 draws. Two
additional tests check stochastic pairing and the low-attainment label. No A9 measurements are included.

## pgdiag-a9 provenance

Job 26190738 (`pgdiag-a9-plan-only`) is the initial plan-only audit
from 1 December. Its script SHA-256 is
`025c0b5d9455d54e3dc905e2cce10d0c285607fc9bdfaf11e47e52a8223231de`.
It verifies plan/corpus hashes, compares original G1 and rounded-query
tie sets, and schedules a fixed-seed Euclidean teacher diagnostic.
The final PBS check reports exit -29 after 2:01:20. The scheduler log
confirms walltime exceeded 7,200 seconds. Its system reference BLAS
was too slow. It wrote eight partial plan cells and audit.log, with
no completed aggregate or teacher output. It contributes no accepted
evidence. Accepted evidence came from
26190886/26191093, recorded in the dated A9 independent review.
The job and its output directory were left untouched.

Its output directory relative to project storage is
`postgresql-cli-replication-20261129/a9-plan-only-audit-20261201`
with a generated suffix recorded in the earlier review's diagnostic
stage. The exact suffix is recorded below after the current status check.

Exact initial diagnostic stage: `postgresql-cli-replication-20261129/a9-plan-only-audit-20261201.X20D1tvU`.

## Follow-up failure audit

The author requested diagnosis and resubmission after observing a failed
job. All outstanding diagnostic tasks already had successful replacement
jobs. The accepted checksums were verified again during this audit.

| Failed attempt | Cause confirmed from its own log | Successful replacement | Verification |
|---|---|---|---|
| 26190738 | System reference BLAS exceeded the two-hour walltime | 26191093, exit 0 | Final ADDENDUM.json checksum passed |
| 26190886 | Auxiliary ordered-top-30 assertion on exact-score ties | 26191093, exit 0 | Exact equality proved independently for changed ranks; all original tie-set checks retained |
| 26193882 | Cross-parent rename of a read-only staging directory denied | 26196000, exit 0 | Sibling publication succeeded; verification.json checksum passed |

No further submission was needed. The completed sensitivity plans are
already in use by the author's Qdrant campaign. This audit opened only
the PostgreSQL diagnostics' own logs and receipts.
