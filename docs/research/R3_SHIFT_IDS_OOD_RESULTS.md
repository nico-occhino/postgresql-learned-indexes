# R3 Shift IDS and OOD results

**Status: COMPLETE, 29 November 2026.** All eight windows passed
the archived gates. These panels describe retraining under drift
over all 20 snapshots. MQ remains the confirmatory R3a panel and
already supported the frozen hypothesis.
[Frozen protocol](PREREGISTRATION_R3_REPLICATION.md)
[MQ results](R3_SHIFT_MQ_RESULTS.md)

## Jobs and admission

Both arms run the same mutation prefix on each job. E1 reuses
the occupied router and E1R refits it. Each five-snapshot window
uses 1,000 test and 32 validation queries per snapshot across
17 settings (1K–320K). The results below use the test panels.
All eight completion markers and full artifact manifests were
verified in place on MetaCentrum. Archived independent validation
passed stored-plan and live-ID checks, named index and sequential
controls, the frozen tie-aware known-answer rule, and budget
bracketing. The two panels contribute 320 known-answer summaries
and 160 bracketed arm/batch/panel curves including validation.
Minimum exhaustive Recall@30 was 1.000 both raw and tie-excluded
on each panel. The validator reconciled 41,280 bucket selections
per panel. The evaluated test rows had zero fallbacks.

| Panel | Batches | PBS job | Verified artifact manifest SHA-256 |
|---|---|---|---|
| IDS | 0–4 | 26074823 | `d80c7885d6eedb653c26cd270f3559438a6e86c9eb4a73f4ac5dad734ad4884f` |
| IDS | 5–9 | 26076991 | `a1d4b7a67402e0f9f0b6e44d22a77e9331099855ff75acb31b5cf9880b85512a` |
| IDS | 10–14 | 26076996 | `9a5de0fe149e35b9b26d27a23ecde389f1814c521e6607c4f04eefada210a555` |
| IDS | 15–19 | 26077003 | `ac08f693dba4355d26b909292304f6029d01a78dea18e5008de537060256de2a` |
| OOD | 0–4 | 26074824 | `8b46c5ef77ac82bbda070341ffe3e763065cfc27afb88f599a4b99463edeaa32` |
| OOD | 5–9 | 26077006 | `724e0b3f288d852a7b196d7cac902193649cb117c6b503846835c9d8f592c4d4` |
| OOD | 10–14 | 26077008 | `ca1c2f494c172a937c75f00c48187e4eb56ab6ea8134fb852a1c4d257f699de7` |
| OOD | 15–19 | 26077010 | `bff27b46e9fed50581ab4a1858f2ee5cc885b18d00804364a3517be1e801395d` |

## Estimands and decisions

Weight batches equally. At nominal 50K, work is realized vectors
scored and recall is measured at that knob. At matched recall,
interpolate the first crossing of mean Recall@30 = 0.90 within
each arm and batch, then average. Resample paired query ordinals
within each batch with 10,000 draws and seed 20261121. Work ratios
use batches with both arms bracketed, and the interval excludes
draws without a paired crossing on that set.

| Panel | PG E1 → E1R R@30 at 50K | Gain pp [95% CI] | Actual scores at nominal 50K | PG W@0.90 E1 → E1R | E1R/E1 work [95% CI] |
|---|---:|---:|---:|---:|---:|
| IDS | 87.30% → 94.66% | +7.36 [+7.15, +7.56] | 53,993 → 51,199 | 67,246 → 31,040 | 0.462 [0.453, 0.469] |
| OOD | 79.69% → 86.84% | +7.15 [+6.95, +7.36] | 53,334 → 51,091 | 118,078 → 74,099 | 0.628 [0.619, 0.636] |

IDS bracketed 0.90 jointly in 20/20 batches, with 0 invalid work-ratio draws. OOD bracketed 0.90 jointly in 20/20 batches, with 0 invalid work-ratio draws.

The intervals support a descriptive reduction in scoring work
on both panels. The frozen R3a decision uses MQ. No confirmatory
decision or across-stream equivalence claim is assigned to IDS
or OOD. Per-batch work, recall and latency percentiles are in the
derived JSON. Latency comparisons apply within the same job and
protocol.

## Matched Qdrant reference

The analysis verifies the shared plan and each snapshot's query
payload, including IDS's batch-specific files, and pairs query
ordinals with Phase 3 Shift job 25859944. The cross-engine columns
are descriptive differences at the nominal 50K knob, which buys
whole buckets.

| Panel | Qdrant E1 → E1R R@30 | Qdrant gain pp [95% CI] | PG − Qdrant E1 pp [95% CI] | PG − Qdrant E1R pp [95% CI] |
|---|---:|---:|---:|---:|
| IDS | 88.14% → 95.42% | +7.28 [+7.09, +7.47] | -0.84 [-1.06, -0.61] | -0.76 [-0.89, -0.63] |
| OOD | 78.37% → 86.91% | +8.54 [+8.32, +8.76] | +1.32 [+1.10, +1.55] | -0.06 [-0.21, +0.08] |

Both engines improve under retraining on each panel. The shared
query and plan contract supports pairing. Router states,
publication timing and realized work can still differ. The
results compare engine-local changes and retain the underlying
cross-engine contrasts without pooling hardware latency.

## Provenance and pending scope

- Frozen R3 revision `c6dbf0cf92b1c69460f513c902035f73725c0818`;
  release `888adc8db5fa9349bb08656228be0c2fd80f395f`. Frozen descriptive
  analysis source `d56aeff582686fc14a385f84a4b3c398aeee9fe8`.
- Raw PostgreSQL runs stay in the temporal DLI campaign on
  MetaCentrum. Paired analysis runs in `results-report-20261129.2tuafT2t`
  with NumPy 1.26.4 and the archived `shift_report.py` (SHA-256
  `274a746210f27724b22b4f22f55a2955d471ddb07979730a22f853aafd724c49`).
- [IDS derived JSON](R3_SHIFT_IDS_ANALYSIS.json), SHA-256 `52bde73660d6d0172cbc6d7414aeb548a45266130e77c96eb39a254d56c940f4`.
- [OOD derived JSON](R3_SHIFT_OOD_ANALYSIS.json), SHA-256 `18520869df6515369972e5351418d23d65831308eb27c1c296db9b872f211651`.
- Qdrant Phase 3 Shift archive manifest SHA-256 `40df4592621020cabc444582a2595c7d1f5e7ec6c587fd2c8d1bb692162c2309`.
- Reporting reference, Qdrant final-benchmark results at
  `e657df43596fc276bea4d8caf51be3ae03dcc446`, document SHA-256
  `92a00291857908517993b186eb390b05809b81ba4f2b316b64d80c05b3e9d437`.

No R3 Shift window remains pending. Frozen R3 Constant-R test
windows remain a separate pending study. The five-batch prefix
record preserves the earlier checkpoint.
[Prefix results](R3_SHIFT_IDS_OOD_FIRST_WINDOWS.md)
