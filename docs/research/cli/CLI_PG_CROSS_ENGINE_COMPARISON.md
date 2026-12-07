# PostgreSQL and Qdrant A8 CLI comparison

**Descriptive cross-engine analysis, 1 December 2026.** The comparisons
below are the cells fixed by the [blinded addendum](CLI_PG_CROSS_ENGINE_ADDENDUM.md)
at `7fc28e373dfc14efd5d054f1732afc780d2b0e0e`. No peer or PostgreSQL
decision thresholds were changed. C-CLI remains exploratory.

## Eligibility and measurement

Both engines used SISAP23 CLIP-768, b_max = 500 and seed 20261201.
The staged ledgers, ordered mutation files, live IDs and query panels
were verified in the [plan-identity receipt](../CLI_PG_PLAN_IDENTITY.json).
This reduction also verified the plan SHA-256 against each consumed
archive, the ordered query-ID and Float32 payload hashes against the
plan, terminal receipts, and SHA-256 for each raw log read. There are
20 eligible evaluation batches per panel. W1 and W2 exclude build
batch 0. W3 includes batches 0–19. The three original failed W2
PostgreSQL jobs remain excluded. W1 CLI-I was not run in PostgreSQL
(frozen Option A). Qdrant W1 seed 20261205 is a re-run on the same plan
(run-to-run stability) and stays outside matched comparisons.

Each W@0.90 ratio uses its own engine's jointly attained batches.
The ratios and 95% intervals are the published paired 10,000-draw
estimates, seed 20261204. Qdrant labels are its native A8 decisions.
The derived join also retains Qdrant's adjusted interval for family
204. PostgreSQL uses its registered 80% work-attainment threshold.
Where attainment differs, ratios may summarize different batch sets.
PG computes G1 against SQL exact gold over stored halfvec. Qdrant
uses its cosine-normalized Float16 representation. PostgreSQL windows
and Qdrant W3 panels have independent prefix replays. There is no
cross-engine statistical verdict or latency comparison.

## Prespecified variant comparisons

| Workload | Panel | Variant / CLI | PostgreSQL work ratio [95% CI] | Joint | Qdrant work ratio [95% CI] | Joint | Qdrant A8 decision |
|---|---|---|---:|---:|---:|---:|---|
| W1 | test | C-CLI | 0.392 [0.385, 0.399] | 20/20 | 0.401 [0.394, 0.409] | 20/20 | better (exploratory) |
| W2 | test | CLI-I | 1.000 [1.000, 1.000] | 20/20 | 1.044 [1.036, 1.052] | 20/20 | inconclusive |
| W2 | test | C-CLI | 0.610 [0.603, 0.617] | 20/20 | 0.604 [0.597, 0.610] | 20/20 | better (exploratory) |
| W3 | mq | CLI-I | 0.862 [0.846, 0.877] | 20/20 | 0.930 [0.914, 0.947] | 20/20 | better |
| W3 | mq | C-CLI | 0.400 [0.393, 0.407] | 20/20 | 0.338 [0.333, 0.345] | 20/20 | better (exploratory) |
| W3 | ids | CLI-I | 0.728 [0.712, 0.744] | 19/20 | 0.749 [0.735, 0.766] | 20/20 | better |
| W3 | ids | C-CLI | 0.401 [0.392, 0.410] | 19/20 | 0.435 [0.426, 0.443] | 20/20 | better (exploratory) |
| W3 | ood | CLI-I | 1.022 [1.006, 1.039] | 11/20 | 1.014 [1.002, 1.029] | 20/20 | equivalent |
| W3 | ood | C-CLI | 0.504 [0.496, 0.512] | 12/20 | 0.403 [0.396, 0.408] | 20/20 | better (exploratory) |

- **W2 CLI-I differs.** PostgreSQL work and R50 were identical to CLI,
  with identical logged model and bucket states and neither drift
  trigger firing. Qdrant measured 1.044 on the matched seed and its
  A8 verdict was inconclusive. Its imbalance trigger fired once at
  batch 18, at 8.15488× before maintenance, while PostgreSQL
  recorded zero firings. The logs show different maintenance paths
  and do not isolate the effect of that event. The second Qdrant
  seed is context only.
  [PostgreSQL per-batch trigger audit](CLI_PG_W2_TRIGGER_AUDIT.md)
- **W3 MQ and IDS agree in direction.** CLI-I scored fewer vectors at
  matched recall on both engines. The observed drop was larger on
  PostgreSQL MQ (13.8% versus 7.0%) and closer on IDS (27.2% versus
  25.1%). Those are within-engine reductions.
- **W3 OOD differs in attainment and interpretation.** Qdrant
  bracketed both arms in all 20 batches and classified CLI-I as
  equivalent. PostgreSQL's work ratio uses 11/20 and is descriptive.
  The same issue limits PostgreSQL's C-CLI work comparison (12/20).
  At 50K, PostgreSQL CLI-I lost 0.393 pp and Qdrant's estimate was
  +0.075 pp with an interval spanning zero.
- **C-CLI consistently has lower observed scoring work.** This is an
  exploratory comparison in both engines. Shift MQ and OOD differ
  materially in the observed ratios, and the OOD support differs.

### Fixed-work recall

Deltas are variant minus CLI at 50K actual mean scores, in percentage
points. Interpolation uses finite adjacent grid points only. The 2M
CLI exhaustive gate is excluded. Paired bootstrap uses the same query
positions for both arms within each draw. These are nominal 95%
intervals. Valid draw counts are retained in the derived data.

| Workload | Panel | Variant | PostgreSQL G1 % (CLI → variant) | PostgreSQL Δ pp [95% CI] | Joint | Qdrant G1 % (CLI → variant) | Qdrant Δ pp [95% CI] | Joint |
|---|---|---|---:|---:|---:|---:|---:|---:|
| W1 | test | C-CLI | 97.715 → 99.430 | 1.715 [1.642, 1.791] | 20/20 | 97.729 → 99.407 | 1.679 [1.606, 1.753] | 20/20 |
| W2 | test | CLI-I | 99.827 → 99.827 | 0.000 [0.000, 0.000] | 20/20 | 99.825 → 99.758 | -0.067 [-0.078, -0.057] | 20/20 |
| W2 | test | C-CLI | 99.827 → 99.923 | 0.096 [0.083, 0.109] | 20/20 | 99.825 → 99.928 | 0.103 [0.090, 0.117] | 20/20 |
| W3 | mq | CLI-I | 92.111 → 93.122 | 1.012 [0.881, 1.139] | 19/20 | 92.240 → 92.744 | 0.505 [0.370, 0.635] | 19/20 |
| W3 | mq | C-CLI | 92.111 → 97.467 | 5.356 [5.227, 5.483] | 19/20 | 92.240 → 97.555 | 5.316 [5.184, 5.447] | 19/20 |
| W3 | ids | CLI-I | 97.011 → 97.753 | 0.742 [0.658, 0.828] | 19/20 | 97.150 → 97.764 | 0.614 [0.534, 0.693] | 19/20 |
| W3 | ids | C-CLI | 97.011 → 99.167 | 2.155 [2.074, 2.239] | 19/20 | 97.150 → 99.140 | 1.990 [1.906, 2.074] | 19/20 |
| W3 | ood | CLI-I | 86.967 → 86.575 | -0.393 [-0.555, -0.229] | 19/20 | 86.617 → 86.692 | 0.075 [-0.070, 0.216] | 19/20 |
| W3 | ood | C-CLI | 86.967 → 94.238 | 7.271 [7.118, 7.423] | 19/20 | 86.617 → 94.314 | 7.698 [7.548, 7.849] | 19/20 |

### Grid bounds and unbracketed cells

Qdrant A8 reported no first-point bound for these variant or E1
comparisons. The exact PostgreSQL first-point bounds and missing
crossings are listed below. A bound conveys a work ceiling at the
cheapest measured point. A missed bracket is not extrapolated.

| Workload | Panel | Arm | First-point W bounds | Unattained W batches |
|---|---|---|---|---|
| W1 | test | CLI | None | None |
| W1 | test | C-CLI | None | None |
| W2 | test | CLI | None | None |
| W2 | test | CLI-I | None | None |
| W2 | test | C-CLI | None | None |
| W3 | mq | CLI | 1, 2 | None |
| W3 | mq | CLI-I | 1 | None |
| W3 | mq | C-CLI | 1, 2, 4, 5, 6, 7, 9, 10, 11, 12, 16, 17 | None |
| W3 | ids | CLI | None | 0 |
| W3 | ids | CLI-I | None | 0 |
| W3 | ids | C-CLI | 17 | None |
| W3 | ood | CLI | None | 0, 13, 14, 15, 16, 17, 18, 19 |
| W3 | ood | CLI-I | None | 0, 4, 13, 14, 15, 16, 17, 18, 19 |
| W3 | ood | C-CLI | None | None |

## Prespecified Qdrant comparisons with E1

PostgreSQL CLI/E1 is unavailable in every cell. R3's E1
archives have different plans or panels. W1 CLI-I/E1 appears
here as a Qdrant-only comparison, independent of PostgreSQL
W1 coverage. All Qdrant work cells below attained in 20/20.
C-CLI rows remain exploratory.

| Workload | Panel | Arm / E1 | Qdrant work ratio [95% CI] | A8 decision | Qdrant Δ R50 pp [95% CI] | Joint R50 |
|---|---|---|---:|---|---:|---:|
| W1 | test | CLI | 0.560 [0.549, 0.572] | better | 1.420 [1.335, 1.505] | 20/20 |
| W1 | test | CLI-I | 0.535 [0.525, 0.546] | better | 1.468 [1.381, 1.553] | 20/20 |
| W1 | test | C-CLI | 0.225 [0.221, 0.229] | better (exploratory) | 3.099 [3.007, 3.190] | 20/20 |
| W2 | test | CLI | 0.503 [0.496, 0.512] | better | 0.341 [0.319, 0.364] | 20/20 |
| W2 | test | CLI-I | 0.525 [0.517, 0.535] | better | 0.274 [0.249, 0.298] | 20/20 |
| W2 | test | C-CLI | 0.304 [0.300, 0.309] | better (exploratory) | 0.444 [0.422, 0.467] | 20/20 |
| W3 | mq | CLI | 0.355 [0.349, 0.362] | better | 18.312 [18.052, 18.577] | 19/20 |
| W3 | mq | CLI-I | 0.331 [0.325, 0.337] | better | 18.816 [18.555, 19.084] | 19/20 |
| W3 | mq | C-CLI | 0.120 [0.118, 0.123] | better (exploratory) | 23.627 [23.367, 23.892] | 19/20 |
| W3 | ids | CLI | 0.254 [0.249, 0.260] | better | 11.964 [11.723, 12.195] | 19/20 |
| W3 | ids | CLI-I | 0.190 [0.186, 0.195] | better | 12.577 [12.339, 12.812] | 19/20 |
| W3 | ids | C-CLI | 0.110 [0.108, 0.113] | better (exploratory) | 13.953 [13.708, 14.191] | 19/20 |
| W3 | ood | CLI | 0.545 [0.538, 0.553] | better | 13.239 [13.002, 13.474] | 19/20 |
| W3 | ood | CLI-I | 0.553 [0.546, 0.563] | better | 13.314 [13.069, 13.559] | 19/20 |
| W3 | ood | C-CLI | 0.219 [0.216, 0.223] | better (exploratory) | 20.936 [20.691, 21.183] | 19/20 |

## Descriptive diagnostics

### Stored-representation versus source gold

For each arm, average the 50K interpolated recall across its attained
batches and report G1 minus source-gold recall in percentage points.
This measures sensitivity to the engine's own scoring and tie-aware
gold convention. It does not isolate storage quantization from ties.
A source-only work frontier was outside the addendum.

| Workload | Panel | Arm | PostgreSQL G1 − source pp [attained] | Qdrant G1 − source pp [attained] |
|---|---|---|---:|---:|
| W1 | test | CLI | 0.068 [20/20] | 0.275 [20/20] |
| W1 | test | CLI-I | Unavailable | 0.278 [20/20] |
| W1 | test | C-CLI | 0.031 [20/20] | 0.270 [20/20] |
| W1 | test | E1 | Unavailable | 0.276 [20/20] |
| W2 | test | CLI | 0.013 [20/20] | 0.215 [20/20] |
| W2 | test | CLI-I | 0.013 [20/20] | 0.215 [20/20] |
| W2 | test | C-CLI | 0.005 [20/20] | 0.213 [20/20] |
| W2 | test | E1 | Unavailable | 0.227 [20/20] |
| W3 | mq | CLI | 0.122 [19/20] | 0.188 [19/20] |
| W3 | mq | CLI-I | 0.118 [19/20] | 0.193 [19/20] |
| W3 | mq | C-CLI | 0.087 [19/20] | 0.195 [19/20] |
| W3 | mq | E1 | Unavailable | 0.132 [19/20] |
| W3 | ids | CLI | 0.095 [19/20] | 0.260 [19/20] |
| W3 | ids | CLI-I | 0.075 [19/20] | 0.267 [19/20] |
| W3 | ids | C-CLI | 0.044 [19/20] | 0.267 [19/20] |
| W3 | ids | E1 | Unavailable | 0.267 [19/20] |
| W3 | ood | CLI | 0.175 [19/20] | 0.198 [19/20] |
| W3 | ood | CLI-I | 0.176 [19/20] | 0.207 [19/20] |
| W3 | ood | C-CLI | 0.148 [19/20] | 0.206 [19/20] |
| W3 | ood | E1 | Unavailable | 0.189 [19/20] |

### Maintenance and trigger history

The [fixed-work receipt](../CLI_PG_CROSS_ENGINE_FIXED_WORK.json) retains
each Qdrant batch's trigger, path, training and maintenance seconds.
The [PostgreSQL admission receipt](../CLI_PG_PRIMARY_ADMISSION.json)
retains its corresponding per-batch fields. The table excludes build.
Qdrant maintenance seconds include training. PostgreSQL reports summed
preparation and training plus publication intervals, whose bounds
differ from Qdrant's. W3's Qdrant panels use separate replays, while
PostgreSQL panels share each window replay. Times describe logged
work and do not support cross-engine latency comparisons.

| Workload | Panel | Arm | PostgreSQL drift / growth / DEDRIFT | PG logged s | Qdrant trigger counts (non-None) | Qdrant maintenance s |
|---|---|---|---|---:|---|---:|
| W1 | test | CLI | 0 / 0 / 0 | 2114.1 | None | 545.3 |
| W1 | test | CLI-I | Not run | Not run | None | 597.1 |
| W1 | test | C-CLI | N/A / 0 / 0 | 2279.8 | None | 1304.0 |
| W2 | test | CLI | 0 / 0 / 0 | 127.7 | None | 28.1 |
| W2 | test | CLI-I | 0 / 0 / 0 | 126.7 | 1 Imbalance | 38.0 |
| W2 | test | C-CLI | N/A / 0 / 0 | 36.8 | None | 43.3 |
| W3 | mq | CLI | 3 / 0 / 3 | 921.0 | 3 Entropy | 469.1 |
| W3 | mq | CLI-I | 9 / 0 / 9 | 2979.5 | 7 Imbalance | 1765.4 |
| W3 | mq | C-CLI | N/A / 1 / 1 | 1660.0 | 1 Growth | 1896.8 |
| W3 | ids | CLI | 3 / 0 / 3 | 921.0 | 3 Entropy | 571.8 |
| W3 | ids | CLI-I | 9 / 0 / 9 | 2979.5 | 7 Imbalance | 1508.2 |
| W3 | ids | C-CLI | N/A / 1 / 1 | 1660.0 | 1 Growth | 1890.7 |
| W3 | ood | CLI | 3 / 0 / 3 | 921.0 | 3 Entropy | 543.6 |
| W3 | ood | CLI-I | 9 / 0 / 9 | 2979.5 | 7 Imbalance | 1479.4 |
| W3 | ood | C-CLI | N/A / 1 / 1 | 1660.0 | 1 Growth | 1733.6 |

### Qdrant context outside the matched set

- Qdrant's published A9 selection scores are 0.4394 for C-CLI
  and 0.9586 for CLI-I. C-CLI was selected. This selection is
  cited as peer context. PostgreSQL made no A9 selection.
- Qdrant's two W2 CLI-I/CLI ratios were 1.044 (inconclusive)
  and 1.077 (worse). Only the first uses PostgreSQL's plan.
- In the repeated W1 same-plan run, one of four MLP runs varied
  by about 5% and C-CLI/E1 varied by about 0.05%. These are
  same-plan work ratios and do not compare model bytes.
- Qdrant W3 IVF, 20261205, job 26079665 is **failed gate
  (walltime), descriptive only**. See the [A7.5 annotation](CLI_PG_CROSS_ENGINE_ADDENDUM.md). No affected IVF cell enters
  the matched analysis. Batches 1–18 are descriptive within Qdrant.
[Published A8 results](https://github.com/nico-occhino/qdrant/blob/b16249a43c1afe59add421d33d4062a85d9e2799/research/dli/final_benchmark/RESULTS_A8_CLI.md)

## Provenance

- Peer commit `b16249a43c1afe59add421d33d4062a85d9e2799`.
  A8 report SHA-256 `30b216ae02b93eb85eae2652272615634ca5739d02cf4722984ca0e4e83c4ff0`.
  A8 work JSON SHA-256 `5322018768b9094e8495689e114d622764dd1769d66d25231e209e3f97c0ba8b`.
  Peer input manifest SHA-256 `5e9b4fbf985c340f93ca1411a418e59084a5ccb11f81d679bda4793e18536baf`.
- PostgreSQL primary results revision `84f5f32b204effad372bc42a692cb0cbd61b88fd`.
- The supplementary fixed-work reduction ran on MetaCentrum at
  `cross-engine-20261201.Sh8tTFBd` relative to the campaign archive root.
  Driver SHA-256 `06c4d37a83745be00a39a3613ce1ffb47e1f94d101c90a8411f6bc27ec519c48`.
  [Fixed-work receipt](../CLI_PG_CROSS_ENGINE_FIXED_WORK.json), SHA-256 `33935fa3d314989cd13d7cd86c9fe0658b073f9ea2822652bcd6c06f9000a5bd`.
  The published projection is under `eligible/` in that directory.
  It retains the nine frozen variant cells and 15 peer E1 cells.
- [Work-only matched join](../CLI_PG_CROSS_ENGINE_WORK_JOIN.json)
