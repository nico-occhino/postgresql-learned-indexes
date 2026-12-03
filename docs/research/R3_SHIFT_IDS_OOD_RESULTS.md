# R3 Shift IDS and OOD — full descriptive results

2 December 2026. All four windows per panel have completed, and their artifact manifests were independently rechecked in place on 2 December. The existing derived analyses and their November 29 checksum manifest agree. Each archived gate record reports 40 known-answer checks and 20 bracketed curves. On 3 December the frozen independent validator was rerun on all eight archives; every output matched its archived validation report byte for byte.

| Panel | Jobs, windows 0–4 / 5–9 / 10–14 / 15–19 | E1 → E1R recall at nominal 50K | Gain pp [95% paired CI] | Scores at 0.90 E1 → E1R | Work ratio [95% paired CI] |
|---|---|---|---|---|---|
| IDS | 26074823 / 26076991 / 26076996 / 26077003 | 87.30% → 94.66% | +7.36 [7.15, 7.56] | 67,246 → 31,040 | 0.462 [0.453, 0.469] |
| OOD | 26074824 / 26077006 / 26077008 / 26077010 | 79.69% → 86.84% | +7.15 [6.95, 7.36] | 118,078 → 74,099 | 0.628 [0.619, 0.636] |

Each panel has 20 matched snapshots; bootstrap uses 10,000 paired resamples, seed 20261121. Matching at recall 0.90 was bracketed in all 20 snapshots. At nominal 50K, Qdrant's corresponding retraining gain was +7.28 pp [7.09, 7.47] on IDS and +8.54 pp [8.32, 8.76] on OOD. These panels are descriptive, not the frozen confirmatory MQ test. The databases use different storage and scoring paths; do not infer cross-engine latency or isolate a cause from this comparison.

PostgreSQL release 888adc8db5fa9349bb08656228be0c2fd80f395f, freeze c6dbf0cf92b1c69460f513c902035f73725c0818. The analysis refers to Qdrant job 25859944 and archive manifest SHA-256 40df4592621020cabc444582a2595c7d1f5e7ec6c587fd2c8d1bb692162c2309. Derived JSON hashes are IDS 52bde73660d6d0172cbc6d7414aeb548a45266130e77c96eb39a254d56c940f4 and OOD 18520869df6515369972e5351418d23d65831308eb27c1c296db9b872f211651. Raw archives remain on MetaCentrum.

## Independent validator rerun — 3 December

The full validator was executed on MetaCentrum with Python 3.12.15, NumPy 1.26.4 and psycopg 3.2.13. Its source SHA-256 `77bf3b809e3e1ce4f6911f606d17f0d282aef99c66c42f280a176efd6f8cb110` matches the file at frozen release `888adc8`. Each command supplied the archived plan and reference, exact window boundaries, both E1 arms and the panel. Every output below matched `validation.json` byte for byte; the 28 November archive artifact manifests were independently rechecked on 2 December. No new PBS job was submitted.

| Job | Panel / window | Validator-output SHA-256 |
|---|---|---|
| 26074823 | IDS 0–4 | `ae00a300e37f8b9d3bf20873a140e3ea57eb0f402bcaa7101e2a5a8fe3a67ff5` |
| 26076991 | IDS 5–9 | `93d75e365eaf0604355390ce86f972ab40f48102230a1c5e12b34d7a8ec3cdbe` |
| 26076996 | IDS 10–14 | `06736139a5597a4efc9cdcb38b5222c9b024c2f778e6efcab732f02b97fc2f27` |
| 26077003 | IDS 15–19 | `20c4c9aa26219052dd7620e3c544977844e1359e213ec4867bf1c1a4cc8a6dad` |
| 26074824 | OOD 0–4 | `b98e22e70d1aeb19597a7c69f1e85a290768da26d37dbf74cb46d82c25132d70` |
| 26077006 | OOD 5–9 | `ef727222c5d9431b3a99d1ff9705287945542ed91ad33978a467931179c97008` |
| 26077008 | OOD 10–14 | `be6229c1d91a2f4f0bbf8246be7e7b0151f1d182297956c8ff79e9bd1654f723` |
| 26077010 | OOD 15–19 | `82b6d989bd460ecbf02b271fb046d7217877845cbea9cc4df3f60c83762b8612` |

The new outputs remain under the MetaCentrum project stage `r3-validator-rerun.6CMb71SL`; no raw run files were copied locally.
