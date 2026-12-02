# R3 Shift IDS and OOD — full descriptive results

2 December 2026. All four windows per panel have completed, and their artifact manifests were independently rechecked in place on 2 December. The existing derived analyses and their November 29 checksum manifest agree. Each archived gate record reports 40 known-answer checks and 20 bracketed curves. This report uses that existing analysis; it does not claim a fresh execution of the full independent validator.

| Panel | Jobs, windows 0–4 / 5–9 / 10–14 / 15–19 | E1 → E1R recall at nominal 50K | Gain pp [95% paired CI] | Scores at 0.90 E1 → E1R | Work ratio [95% paired CI] |
|---|---|---|---|---|---|
| IDS | 26074823 / 26076991 / 26076996 / 26077003 | 87.30% → 94.66% | +7.36 [7.15, 7.56] | 67,246 → 31,040 | 0.462 [0.453, 0.469] |
| OOD | 26074824 / 26077006 / 26077008 / 26077010 | 79.69% → 86.84% | +7.15 [6.95, 7.36] | 118,078 → 74,099 | 0.628 [0.619, 0.636] |

Each panel has 20 matched snapshots; bootstrap uses 10,000 paired resamples, seed 20261121. Matching at recall 0.90 was bracketed in all 20 snapshots. At nominal 50K, Qdrant's corresponding retraining gain was +7.28 pp [7.09, 7.47] on IDS and +8.54 pp [8.32, 8.76] on OOD. These panels are descriptive, not the frozen confirmatory MQ test. The databases use different storage and scoring paths; do not infer cross-engine latency or isolate a cause from this comparison.

PostgreSQL release 888adc8db5fa9349bb08656228be0c2fd80f395f, freeze c6dbf0cf92b1c69460f513c902035f73725c0818. The analysis refers to Qdrant job 25859944 and archive manifest SHA-256 40df4592621020cabc444582a2595c7d1f5e7ec6c587fd2c8d1bb692162c2309. Derived JSON hashes are IDS 52bde73660d6d0172cbc6d7414aeb548a45266130e77c96eb39a254d56c940f4 and OOD 18520869df6515369972e5351418d23d65831308eb27c1c296db9b872f211651. Raw archives remain on MetaCentrum.
