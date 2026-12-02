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
A9-A, A9-B and A9-C. Author-confirmed full-schedule counts are 14, 56
(14 cells × 2 baselines × work/latency), and 70 (10 cosine cells ×
7 work comparisons), respectively. These counts are enforced, including for mirrored sensitivity cells.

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

## Recorded readings and author rulings

The author confirmed family sizes, ordinary decision intervals and whole-draw
rejection on 1 December 2026. Other implementation conventions are disclosed
below for independent comparison.

| Exact preregistration text | Reading used |
|---|---|
| “Bonferroni-adjusted intervals are reported for each family below.” (§5); “up to 14 decisions” (A9.5) | Full scheduled family counts remain fixed, supplied in the manifest. Work and latency each count as decisions in A9-B, consistent with the earlier explicit primary family-B count of 30. A9-C includes all seven A9.4b work comparisons per cosine cell. |
| “if R(DLI-best, E1) ≤ 0.90 and the 95% CI upper bound is < 1” (A9.5) | Family A decisions use the ordinary 95% interval. B/C also use ordinary 95% intervals because §5.2 says “the CI” without specifying adjusted. Both ordinary and Bonferroni intervals are always reported. The author confirmed this for all families on 1 December 2026. |
| “where both arms attain. The attainment share is reported.” (§4) | Point R is the ratio of equal-batch means on observed jointly attaining batches. Zero such batches gives null R and “not attained”. No extrapolation. |
| “A ratio with an attainment share below 80% is descriptive.” (§5.3) | Use the 20 registered post-build snapshots as denominator. Missing or failed jobs stay failed gates. |
| “batch-stratified query bootstrap with 10,000 resamples and seed 20261204” (§5) | Keep batches fixed. Independently sample queries within each batch with replacement, and share each draw between arms and all budgets. Recompute mean recall, mean work and crossings per draw. Use NumPy PCG64 and restart that seed for each comparison. |
| “where both arms attain” (§4), with no resample rule | Observed joint batches are fixed. A draw losing attainment at any of them is invalid for work. Valid/invalid draw counts are reported. This avoids changing the batch estimand within a draw. |
| “Latency per batch is the median timed query latency at the first grid point whose full-panel mean G1 recall is ≥ 0.90. That point is held fixed within bootstrap resamples” (pre-data analysis rules) | Bootstrap paired timed-query medians at those observed fixed points. Ratio is mean of batch medians for X over mean for Y. Per-batch p50 and p95 are also retained. Work and latency receive separate decisions. Both reject the whole draw
if any observed joint batch loses work attainment, with the count reported
as resamples_not_reached. |
| “on work and latency” (A9.5), and “a work-only verdict against HNSW is never reported on its own” (§5.2) | No composite verdict is invented. A9-B always emits both metrics. Missing independently timed rows suppress the work decision as not decidable. A9-C remains work only. |
| “an upper bound on the baseline Y means the true R ≥ the reported R” (A2.2) | Apply the specified direction rule if any included batch is bounded. Both arms bounded means not decidable. Report original decision and bound batches. |
| “the count of supported cells out of those run” (A9.5) | Report scheduled cells run, gate-passing cells and supported cells separately for primary and f16_query. Failed scheduled attempts remain in the run denominator. |
| “CLI-best against DLI-best, HNSW and S-LMI/4” (A9.5); “Family A9-C adds R(CLI, DLI-best), R(CLI, HNSW), R(CLI, S-LMI/4) and R(C-CLI, CLI)” (A9.4b) | Put each contrast explicitly in the manifest, with X as left/numerator. C-CLI contrasts retain their exploratory flag. No CLI arm is added for metric datasets. |
| “computed from these 8 runs with the frozen estimator” (A9.6c) | f16_query rows must come from the separate admitted sensitivity runs, paired within their own variant. Original hit counts cannot be rescored offline. |
| “CI is inside [0.95, 1.05]” (§5.2) | Equivalence includes the endpoints. Better and worse use strict inequalities. Percentiles use NumPy's default linear quantile interpolation. |

## Independent checks

Nineteen synthetic tests cover first crossing, no attained grid point, a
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

## Shared synthetic fixture format and expected answers

The committed shared_fixture/ tree is generated from build_fixture.py.
expected.json is hand-authored and copied from fixture_expected.json,
which is the source of the expected decisions. All inputs are synthetic.
FILES_SHA256.json pins every fixture file except itself. The manifest
lists the exact row files and their SHA-256. It uses two query IDs and
two budgets per batch to make the planted answers inspectable.

Native arms have run/batches.jsonl, run/batch_00 through batch_20 with
rows.jsonl and timed_rows.jsonl, and run/summary.json. Work rows contain
set, query, budget, policy, recall30_g1 (integer hits), scored_total and
elapsed_ns. Timed rows contain query, set, budget, policy and elapsed_ns.
The native batch number is supplied by its directory/manifest.

The CLI arm has rows.jsonl, batches.jsonl and summary.json directly under
its arm directory. Each row additionally carries batch and scored.
Its policy and elapsed fields are synthetic conveniences. The analyzer
uses scored for work and does not infer a separate timed sweep from it.
The fixture mirrors the row organization and required consumed fields,
with minimal synthetic summaries and ledgers. It supplies no production
binary, oracle or storage gate evidence.

The killed arm contains batches 0–3 only, FAILED.json and no summary.
Its manifest declares a failed completeness gate. The missing arm has
gate=missing and no files. Both stay excluded from decisions, with their
labels retained. The other arms have all 21 batches.

For interpolation, recalls are 0.6 and 1 at work 10 and 30, giving W=25.
Scaling work by 0.8 gives W=20 and R=0.8. The upper-bound numerator
already reaches target at work 10, giving R=0.4. Identical arms have
R=1 exactly. The nonattaining arm tops out at 0.8 recall. All query rows
within a configuration agree, so eligible bootstrap ratios are constant
and both interval endpoints equal the planted R. The f16q fixture carries
the same numerical examples under its sensitivity tag. This fixture
tests estimator behavior, not an actual change in query representation.

Run the fixture with the normal analyzer and compare its case_id values
against expected.json. The normal command was also verified with all 10,000 draws on all ten
cells, matching the manual decisions and constant intervals. The unit
test covers all cases with 20 draws for speed; the separate core and resample-rejection tests use 10,000 draws.
The extra C-CLI versus CLI cell has identical work and an equivalence
verdict. The CLI examples are work-only. The unindexed native example emits
descriptive decisions for both work and latency.

## Two-implementation comparison protocol

1. Wait until every scheduled A9 job is final. Freeze one manifest
   containing all attempts, admitted arms, missing cells, failed
   completeness gates, primary/sensitivity variant pins, policies,
   budget grids, query identities, topology labels, and every consumed
   file path plus SHA-256. Record that manifest's own hash.
2. Run both implementations on exactly that immutable list. Pin each
   analyzer commit, NumPy/runtime version, RNG convention and execution
   command. Preserve their original outputs before comparing.
3. Normalize field names into this analyzer's schema without recomputing
   values. Both normalized outputs retain the same manifest_sha256,
   dataset/workload/family/variant/arm identities and metric inventories.
4. compare.py requires every R, ordinary CI endpoint and Bonferroni
   endpoint to agree to 1e-9 relative tolerance. Zero must match exactly.
   Nulls must match nulls. Every decision and reporting label must match
   exactly. It also checks attainment, bound batches, draw counts and
   the Family A9-A summary.
5. Every mismatch is reported with its comparison and field. Preserve
   both outputs, diagnose against the frozen specification and author
   rulings, and document the resolution before reporting results.
   Thresholds, inputs and estimator choices are never tuned to obtain
   agreement.

No production input list has been assembled or executed by this task.

## Alignment checkpoint — author rulings, 1 December 2026

Family sizes 14/56/70 are now mandatory, including when a cell is
missing, descriptive or a mirrored f16q sensitivity. Ordinary 95%
percentile intervals alone decide. Adjusted intervals are reported.
Whole bootstrap draws that lose target attainment in any point-estimate
batch are discarded for work and latency, with resamples_not_reached.
The sensitivity tag is exactly sensitivity (A9.6c), retained separately
from topology and admission labels.

Known answers separately exercise all three rulings. The committed
fixture has ten comparison cells and 279 checksum-pinned synthetic
files. The generator and manual expected JSON allow either engine's
analyzer to consume the same bytes. This checkpoint is committed
locally under the author's instruction to wait before pushing.

## 2 December 2026 — A9.6d / A7.5 and archive admission

The landmark W1 S-LMI/4 job 26183789 failed full completeness after
walltime during batch 20. The synthetic a75 arm mirrors this case with
batches 0–19. It declares gate=partial and a75=true. Its comparison uses
only paired batches 1–19, produces R and both intervals, and omits the
decision and unadjusted_decision fields for every metric. Its label is
incomplete, descriptive (A7.5). These descriptive cells never contribute
a confirmatory verdict. Family sizes remain 14, 56 and 70.

This is separate from the earlier killed synthetic arm, which demonstrates
a wholly failed admission. The fixture now has eleven cases. Nineteen tests pass, including the matched 19-batch A7.5 scope, absence
of verdict fields, corruption detection and completion-commit mismatch.

check_archives.py hashes every file listed in each admitted SHA256SUMS
with sha256sum -c. It never interprets work rows or timed rows. Its only
parsed research receipts are COMPLETE.json, gates.json, oracle.json and
the CLI analysis.json runs.*.gates.pass booleans. Plan hashes are computed
from plan inputs. Jobs 26183810 and 26183789 are skipped for ordinary
archive checks as authorised.

draft_inputs.py produces the separate reviewable agreement inventory,
with $ROOT paths, job and study identifiers, plan digest, archive checksum
manifest digest and admission scope. It independently compares the
archived plan.json.sha256 receipt with the external immutable plan.
For 26183789 it uses the killed-run.sha256 produced by gate job 26209089
and checks that job's partial-gate and oracle booleans once available.
It keeps the inventory in DRAFT for independent verification before
either analyzer executes on A9 results.

The four full-completeness decisions involving landmark W1 S-LMI/4
are missing. Its retained-batch comparisons are descriptive. Neither
family size is reduced. No A9 work, recall or latency value is consumed
by this integrity task.

### Independent check execution

One read-only PBS job, 26209188, was submitted with 2 CPUs, 96 GB RAM
and a two-hour limit. Its input inventory contains exactly 85 job
attempts from the pinned manifests, with 83 ordinary checks and the
two authorised skips. Source pins are embedded in the resulting JSON.

The initial AGREEMENT_INPUTS_DRAFT.json lists 84 analysis arms, excluding
the superseded A9.6a failed attempt. Its archived plan receipts match all
83 completed external plans. The A7.5 checksum is filled only from
26209089's killed-run.sha256 after that job's receipts become available.
This draft is an archive inventory, not an executed analysis manifest.

The separate A7.5 gate job 26209089 exited 0 in 1:03. Its root
oracle.pass and gates_batches_0_19.pass receipts are true, and its
receipt SHA256SUMS check passed. The killed-run.sha256 digest is
4f639a64c32d4ce4dc376f0663a53c6ba949e3b645d04d9d3b642705db708487.
These receipts support the retained-batch descriptive scope only.
The full-completeness failure remains.

### Completed independent receipt check — 2 December 2026

Job 26209188 exited 0 in 13:41, within its two-hour limit. All 83
completed archives passed sha256sum -c and the selected completion,
gate and oracle fields matched the pinned manifests. There were zero
disagreements. The report retains both authorised skipped attempts,
for 85 per-job rows in total. The failures remain documented.

[A9_ARCHIVE_CHECK_2026-12-02.json](A9_ARCHIVE_CHECK_2026-12-02.json)
SHA-256:
`250d4a114fbe503d21bbe0f90cc28aef158c4a1c29238f0f25133e5cd41bc0e2`.

[AGREEMENT_INPUTS_DRAFT.json](AGREEMENT_INPUTS_DRAFT.json)
contains 84 analysis arms, including the incomplete A7.5 arm. It
excludes the superseded failed 26183810 attempt. All 84 archived or
gate-job plan receipts agree with the corresponding external plan.
All archive checksum-manifest digests are present and there are no
unresolved inventory issues.
SHA-256:
`78acc0832519d8cc5672d90495d71ae5a8f2dcfdc9c5c9cabbb523b64984ba8c`.

Both source manifests are pinned in the JSON by exact commit and
SHA-256. The verification stage relative to the project root is
`postgresql-cli-replication-20261129/independent-a9-archive-check-20261202.KWCVmPGr`.
The original report, job log and output checksum receipt remain there.

The list remains DRAFT pending Claude's independent verification.
No A9 estimand was evaluated, and no work, recall or latency field was
parsed during this task. Archive files were consumed as bytes by
sha256sum only. Nineteen synthetic tests and the added A7.5 full
10,000-resample check pass.

## Authorised agreement execution — 2 December 2026

run_agreement.py adapts the author-verified 84-arm inventory into the
existing estimator's manifest schema. It verifies the frozen inventory
hash, each plan and checksum-manifest hash, and every consumed row file.
It selects the served policy, excludes the CLI exhaustive gate point
at budget 2,000,000, and derives the complete query/grid inventory from
admitted inputs. The estimator remains analyze.py at b09e652.
Each comparison has its own seed-20261204 stream and 10,000 resamples.
Independent processes evaluate comparisons without sharing RNG state.

The inventory adapter is pinned separately from the estimator. Loaded
NumPy, Python, thread counts, source hashes and command are recorded.
The peer analyzer output is opened only after both completion states
are verified. The first estimator attempt retained a latency-draw
rejection rule that A9.6e later identified as inconsistent with the
frozen estimator; that failed attempt and its diagnosis are preserved
in the agreement history below.

Topology annotations are deferred until post-final normalization.
The estimator receives a null plain-tail annotation during execution.
It has no role in the numeric estimator or decision. Existing
partially-unindexed labels are retained by the pinned estimator.

### Pre-comparison normalization

normalize_agreement.py and report_agreement.py were prepared before either
production output was opened. They copy estimates and endpoints directly.
Registered metrics are work for A9-A and A9-C and work plus latency
for A9-B. Generic estimator A9-A latency diagnostics are outside the
registered comparison inventory. Arm spelling S-LMI/4 maps to S-LMI4,
and variant f16q maps to f16_query. Bounds use the X/Y order.
Primary is variant metadata, while incomplete, partially unindexed,
sensitivity and exploratory annotations remain reporting labels.

The normalization preserves the peer's label strings. Exploratory=true
in the independent result maps to exploratory (C-CLI). If label spellings
or semantics disagree, the difference is reported. The report lists each
unequal endpoint, decision, label, draw count or admission field, with
both original values. No bootstrap, crossing or ratio is recomputed.

### A9.6d agreement outcome — 2 December 2026

The requested run and comparison are complete. The agreement gate failed.
See [A9_AGREEMENT_2026-12-02.md](A9_AGREEMENT_2026-12-02.md) for all 544
field mismatches, the 34 static-comparison guard failures, four computed
CI discrepancies, runtime pins and every derived-file hash.

Both jobs were final before the peer output was opened. Every available
independent R agrees at the required tolerance. Neither estimator was
changed after the comparison. Post-run normalization only preserves
failure records and maps the provided pre-bound decision field.
Twenty-four local tests pass. Further estimator changes await the
author's decision against the frozen text.

## A9.6e author-authorised alignment — 2 December 2026

This change follows sight of the unchanged Qdrant output from 26210329.
It implements the author's A9.6e rulings before the single authorised
rerun. Historical reports and failed-run artifacts remain preserved.

The estimator no longer rejects per-query work drops. A3's static-LMI
widening restarts are compatible with interpolation on batch means.
Archive gates are a separate prior admission step. A synthetic arm
contains a work drop for one query and rising batch-mean work and
passes the row reader and crossing check.

For work, a rejected batch immediately ends that resample's draws.
Latency has a separate RNG restarted from seed 20261204, fixed observed
grid points, and no rejected draws. The black-box reference trace check
executes only the frozen reference ratio on synthetic arrays. Every RNG
draw, ratio, interval and rejection count matches. The test harness
loads the pinned reference from a read-only Git object in memory and
does not copy its implementation into this repository.

The reference fixture uses two batches and four queries. At 10,000
resamples it makes 14,975 work-draw calls, rejects 5,025 work draws,
and makes all 20,000 latency-draw calls with zero rejections. Its
trace hashes and reference-source hash are recorded in
[A9_6E_SYNTHETIC_REFERENCE_TRACE.json](A9_6E_SYNTHETIC_REFERENCE_TRACE.json).

Normalization maps both descriptive decision spellings to descriptive.
The A9-C HNSW warning is carried as a reporting label on both sides.
No numeric value is altered in normalization. The frozen inventory,
family sizes, resample count, seed, thresholds and peer output stay
pinned. Remaining mismatches will be reported without a second rerun.


## A9.6e rerun outcome — 2 December 2026

The single authorised rerun passed. Job 26211610 completed 118
comparison tasks with no errors, using analyzer commit
6af6c081874f542428ab9db8de4d1de4dfcc35ce and the unchanged frozen
input list. The output checksums passed. Normalization-only comparison
with the unchanged Qdrant job 26210329 output found zero mismatches
across all 150 comparisons, within 1e-9 relative tolerance for every
R and interval endpoint. Decisions and reporting labels match.

The alignment and rerun followed sight of the peer output, as A9.6e
allows. No A9 run data were copied locally. See
[A9.6e agreement rerun](A9_6E_AGREEMENT_RERUN_2026-12-02.md) and its
[compact derived JSON](a9_6e_agreement_summary.json).
