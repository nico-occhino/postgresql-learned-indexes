# Insert-only and imbalance-trigger first windows

26 November 2026 · Accepted individual windows. The frozen campaigns
remain incomplete and their full-stream analyses have yet to run.

## Archive and correctness gates

| Study | Job and node | Walltime | PBS memory | Archive files |
|---|---|---:|---:|---:|
| Frozen Insert-only, batches 0–5 | [25998622](https://my.metacentrum.cz/jobs/25998622.pbs-m1.metacentrum.cz), elmu1-1 | 04:57:27 | 41.79 GiB | 153 |
| Independent Shift trigger, batches 0–2 | [26000095](https://my.metacentrum.cz/jobs/26000095.pbs-m1.metacentrum.cz), turin28 | 03:28:12 | 10.60 GiB | 227 |

Both jobs exited 0. The remote archive and its WSL copy passed every
listed checksum. The independent validators reproduced their in-job
JSON byte for byte. The Insert-only runner used release 888adc8 under
freeze c6dbf0c. The trigger driver used c9d2902, release 888adc8 and
preregistration 7dedbad. Its independent source plan and inputs matched
the pre-data pin.

| Evidence | Insert-only | Trigger |
|---|---|---|
| Artifact manifest SHA-256 | `86b1a8f5b248ace3fae50231181c8d4cf1bc743c7db786ee3a4833e35683c91f` | `4fb0872bd6c96d967beb47cc97e8ae7c5f849d501c00dec49a0f78171b1ed4c2` |
| Deployment manifest SHA-256 | `bbe334a1bd4aafad618d3aae5fa19b1dabaab06d34c19ba5da74f8daa1c2f1fe` | `f30fc57a1d692c2a39ab9d959b8a96de1b3752577481fd360c24253a63002f70` |
| Independent validation SHA-256 | `041f9f4c3b1bbd5d0398433fd191f4f2afed375e9f236fc07e046d52b73583b7` | `cf8711cc8222709f3db18c730833486c8adc7c8a5656b4b7801ac78a1b4620fb` |

The renewed Kerberos session restored access after the initial
archive inspection was blocked. WSL archives are in research-admin
campaigns `2026-11-26-pg-r3-insert-only` and `2026-11-26-pg-shift-trigger`.

## Insert-only

The four arms ran on the same node with identical live sets and
test panels. The independent gate verified sequential exact and
named approximate plans, checked the reconstructed live IDs, and
recomputed recall against the pinned gold. The lowest raw
known-answer recall was 0.9999. Every default HNSW `ef_search=30`
query returned 30 distinct live IDs, across 6,000 test and 192
validation queries. At this first setting, test recall exceeded
0.90 in all six batches. Its observed mean latency is therefore an
upper bound for achieving the target under the frozen first-point
rule. All remaining arms bracketed the target on every test snapshot.

### Within-node mean server latency at Recall@30 = 0.90

| Batch | Live rows | E1 ms | IVFFlat ms | Default HNSW upper bound ms | HNSW m=4 ms |
|---:|---:|---:|---:|---:|---:|
| 0 | 100,000 | 8.983 | 3.810 | 0.950 | 1.224 |
| 1 | 145,000 | 10.075 | 5.925 | 1.248 | 2.021 |
| 2 | 190,000 | 11.053 | 8.020 | 1.431 | 2.728 |
| 3 | 235,000 | 11.832 | 10.051 | 1.542 | 3.029 |
| 4 | 280,000 | 12.922 | 12.054 | 1.628 | 3.394 |
| 5 | 325,000 | 20.705 | 14.032 | 1.726 | 3.999 |

Default HNSW remained fastest even at its observed above-target
setting. For batch 5 it achieved 91.13% recall at `ef_search=30`.
IVFFlat at matched recall took 0.678× E1 mean latency (paired
95% CI [0.628, 0.726]). The default HNSW first-point upper-bound
ratio was 0.083× E1 [0.077, 0.090]; the smaller HNSW ratio was
0.193× [0.171, 0.216]. Intervals use 10,000 shared query-index
draws per batch, conditional on this run and panel.

Default HNSW's batch-0 index build took 122.18 s, versus 28.38 s
for the smaller graph and 3.46 s for IVFFlat. At batch 5 these
indexes occupied approximately 631, 632 and 508 MiB respectively,
versus 1,364 MiB for E1, which builds through publication during
ingestion. The smaller graph had similar relation bytes in this
window and required more search time at the target. These are
trade-offs observed up to 325K, with no result yet for the later
snapshots.

The same-panel Qdrant E1 reference was rechecked against the
24-file manifest and shared plan. At batch 5, interpolated work
at 90% recall was 32,664 vectors in PostgreSQL and 30,315 in
Qdrant. Across the six batches, the per-batch counts were
19,289/17,044, 19,497/18,676, 19,179/18,862, 18,623/17,942,
17,872/16,587 and 32,664/30,315 (PostgreSQL/Qdrant).
These are work comparisons on the shared 13 settings. The
partial results make no stream-wide equivalence or cross-engine
latency claim. The batch-level machine-readable report is
`INSERT_ONLY_WINDOW_00_ANALYSIS.json`, SHA-256
`1e33672e6b9764e55168e1906725086f04a201c22a54fb111d7fbd112347c100`.

## Imbalance-triggered retraining

The independent validation accepted 157,896 timed rows and
matched both exact and full-search gates across all three
arms and both panels. All 36 exact/full summaries showed
1.000 recall. The trigger built an empty level 2 at publication
11 and reused the occupied level-2 router at publication 22.
The largest bucket at that second decision held 1,565 out of
55,000 level-2 vectors across 100 buckets, or 2.85× the mean.
The frozen threshold is 8×. The trigger never opted to retrain
in this window.

| Batch | E1 Recall@30 at 50K | E1R | Trigger |
|---:|---:|---:|---:|
| 0 | 100.00% | 100.00% | 100.00% |
| 1 | 91.70% | 92.78% | 91.70% |
| 2 | 86.94% | 89.72% | 86.94% |
| Mean, equal batch weight | 92.88% | 94.17% | 92.88% |

At batch 2, the 90% recall target took 59,251 scored vectors for
E1 and the trigger versus 51,642 for E1R. Trainer walltimes
through batch 2 were 10.63 s (E1), 94.55 s (E1R) and 9.39 s
(trigger). Trigger census and decision time was 1.53 s total.
The modest E1/trigger timing difference is descriptive.
The equal recalls confirm the policy followed reuse at the
observed opportunities. This window cannot tell whether it
recovers E1R's gain after the threshold fires. The operational
backlog and publication-delay follow-up is separate from
this serial quality run.

## Next decisions

Both first windows clear the integrity and correctness gates.
The Insert-only runtime was below its 12.85 h planning estimate
and peak reported memory was below 64 GiB. The trigger window
also finished inside its resource envelope. These jobs provide
early-scale evidence and do not establish later windows'
peak scratch, recall or runtime. Start with Insert-only 6–10
and trigger 3–5 under the same frozen settings, then check
resource scaling when their larger archives arrive. For the
trigger, retain every planned window and the 8× threshold.
The confirmation uses all 20 batches, and the full-training
cost comes from the final prefix. The 10.12M comparison
remains conditional on completion and acceptance of all
Insert-only windows.

[Insert-only protocol](PREREGISTRATION_R3_REPLICATION.md) ·
[Trigger protocol](../trigger/PREREGISTRATION_DLI_IMBALANCE_TRIGGER.md)
