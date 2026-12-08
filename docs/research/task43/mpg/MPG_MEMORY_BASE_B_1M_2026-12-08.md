# M-PG memory base B measured at 1M — dated note, 8 December 2026

Written before any capped evaluation, under the dated amendment "M-PG B measured at 1M" (protocol, 8 December 2026;
author decision after Qdrant's A14.2): **B = max over the six arms of the peak anonymous memory measured on the 1M
builds during the three full-memory passes at each arm's frozen knob + the configured shared_buffers (256 MiB).**
Supersedes [the 100K B](MPG_MEMORY_BASE_B_2026-12-07.md) (318,783,488 bytes), which stays recorded.

## Measurement
Stage `mpg-bdiag-46e1008` (source `46e1008`), one full-memory job per 1M build, 8 CPUs, 96 GB, no cap; three passes over
the 1,000 test queries at batch 20; cgroup v1 `total_rss` (anonymous) and `total_shmem` (shared) sampled separately at
10 Hz. Every job: exit 0, `SHA256SUMS` verified, consistency gate passed; recall identical in all three passes and
equal to the build's recall at the knob.

| Arm | Job | Build | Knob | Recall (passes 1–3) | Peak anonymous (bytes) | Peak shared (bytes) |
|---|---|---|---:|---:|---:|---:|
| E1 | 26396385 | 26375533 | 28,000 | 0.9112 | 111,243,264 | 290,459,648 |
| DLI-best | 26396388 | 26375534 | 20,000 | 0.9238 | 113,614,848 | 290,463,744 |
| IVFFlat | 26396391 | 26375535 | 8 | 0.9395 | 86,671,360 | 290,430,976 |
| HNSW | 26396392 | 26375536 | 30 | 0.9042 | 83,288,064 | 290,443,264 |
| CLI | 26396393 | 26375537 | 20,000 | 0.9150 | 117,239,808 | 290,484,224 |
| C-CLI | 26396395 | 26375538 | 7,000 | 0.9270 | **132,583,424** | 290,463,744 |

## B
**B = 132,583,424 + 268,435,456 = 401,018,880 bytes = 382.441 MiB** (C-CLI's peak anonymous memory + shared_buffers).
The 1M anonymous peaks of every arm (83–133 MB) exceed the 100K ones (46–50 MB), not only the CLI arms'.

## Budgets ceil_MiB(B + f·F)
| Arm | F (bytes) | f = 1 | f = ½ | f = ¼ (MiB) |
|---|---:|---:|---:|---:|
| E1 | 5,684,077,882 | 5,804 | 3,093 | 1,738 |
| DLI-best | 6,278,718,778 | 6,371 | 3,377 | 1,880 |
| HNSW | 3,723,960,728 | 3,934 | 2,159 | 1,271 |
| IVFFlat | 3,332,448,664 | 3,561 | 1,972 | 1,177 |
| CLI | 2,088,394,927 | 2,375 | 1,379 | 881 |
| C-CLI | 2,280,186,031 | 2,557 | 1,470 | 927 |

## Does every cap hold B and safe server operation?
Every cap exceeds B (smallest: CLI f = ¼, 881 MiB against B = 382 MiB). **Finding for the author before the capped
runs:** the measured shared peak is 290.5 MB in every arm, **22.0 MB above the 256 MiB (268.4 MB) of shared_buffers
that B counts** (PostgreSQL's other shared segments; at 100K the buffers never filled, so this did not show). By the
amendment's wording B uses the configured shared_buffers, so B stays 401,018,880; the measured fixed memory
(132,583,424 + 290,484,224 = 423,067,648 bytes, 403.5 MiB) still fits every cap with room (smallest cap 881 MiB), but
the cache share of every capped run is about 22 MB below the nominal f·F (for CLI at f = ¼, about 4% of its 498 MiB).
No budget is changed here.

## Final B and budgets (amendment of 8 December 2026, author; before any capped evaluation)
**B = 132,583,424 (peak anonymous, C-CLI) + 290,484,224 (peak shared, CLI run; every arm 290.43–290.48 MB) =
423,067,648 bytes = 403.469 MiB.** B is final; later differences between B and use are reported as limitations.

| Arm | f = 1 (MiB / bytes) | f = ½ (MiB / bytes) | f = ¼ (MiB / bytes) |
|---|---|---|---|
| E1 | 5,825 / 6,107,955,200 | 3,114 / 3,265,265,664 | 1,759 / 1,844,445,184 |
| DLI-best | 6,392 / 6,702,497,792 | 3,398 / 3,563,061,248 | 1,901 / 1,993,342,976 |
| HNSW | 3,955 / 4,147,118,080 | 2,180 / 2,285,895,680 | 1,292 / 1,354,760,192 |
| IVFFlat | 3,582 / 3,755,999,232 | 1,993 / 2,089,811,968 | 1,198 / 1,256,194,048 |
| CLI | 2,396 / 2,512,388,096 | 1,400 / 1,468,006,400 | 902 / 945,815,552 |
| C-CLI | 2,579 / 2,704,277,504 | 1,491 / 1,563,426,816 | 948 / 994,050,048 |

Every cap holds B (smallest: CLI f = ¼, 902 MiB against 403.5 MiB). The budgets of the section above (B =
401,018,880) are superseded. **Cross-engine note:** Qdrant's A10.2/A14.2 B is a process base measured at 100K and
frozen with data; "B" differs in definition between the engines, and neither study is a cross-engine comparison.
