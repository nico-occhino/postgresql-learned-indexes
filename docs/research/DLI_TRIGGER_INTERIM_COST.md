# Imbalance trigger cost through batch 11

This interim checkpoint covers the 12 verified Shift snapshots, batches
0–11. Use the ingestion and publication ledger of the longest prefix
(job 26041906) once, since every window replays earlier batches. Recall
pairs come only from each window's measured queries.

| Arm | MQ R@30 at 50K | Router fits | Trainer wall s | Stream client CPU s | Publication wall p50 / p95 / max s |
|---|---:|---:|---:|---:|---:|
| E1 | 78.12% | 12 | 58.08 | 0.63 | 0.47 / 5.81 / 127.31 |
| Trigger | 80.35% | 13 | 63.68 | 0.90 | 0.47 / 5.96 / 123.70 |
| E1R | 83.40% | 110 | 333.26 | 12.09 | 4.77 / 31.29 / 126.23 |

All arms committed 110 publications. The trigger's one extra decision
was publication iteration 44, level 2, with 9.868× max/mean. Its
publication took 28.85 s including 9.11 s of trainer wall time.
Through this prefix the trigger recovered 2.23 pp over E1 and used
19.11% of E1R's trainer wall time. These are partial observations
under the frozen 8× threshold. They do not determine the full-stream
verdict.

The captured CPU field measures client-side export and spool work. The
archives did not record trainer process CPU per arm, so that field is
null. Whole-job PBS CPU was 07:49:45 across all arms, input work and
query capture. The latency column measures synchronous maintenance
entry through commit. Separate buffer-ready timestamps were not
captured, so independent ready-to-publication delay is unavailable.

Windows Research-Results/2026-11-27-pg-r3-and-trigger holds
TRIGGER_THROUGH_BATCH_11_COST.json with exact figures and source ledger
hashes. Its SHA-256 is
ccbd5eb35e464824e88f6362441955adf9aca4ba4ae5f4b1da253ee21532e075.
