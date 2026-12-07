# R3 primary archive checkpoints

## Shift MQ batches 0–4, 24 November 2026

PBS job 25910367.pbs-m1.metacentrum.cz exited 0 on turin4 after 05:48:23,
with peak memory 43,188,260 KiB. The full archive was verified on
MetaCentrum, copied to the dated 2026-11-24-pg-r3 research-results directory
and verified again. Independently rerunning the frozen validator reproduced
validation.json byte for byte. Source and deployment pins are in
[the submission manifest](../../../native/dli/experiments/r3_primary_submissions.json).

- Artifact manifest SHA-256: 396bd4bd2a761b9bab2057efe74794e6ca5ad563a702c40bb85e5d7e64e43d84.
- Deployment manifest SHA-256: bbe334a1bd4aafad618d3aae5fa19b1dabaab06d34c19ba5da74f8daa1c2f1fe.
- Plan parity, live-ID ledgers, named plans, timed/traced IDs and zero-fallback
  accounting passed. All 40 raw and tie-excluded gate reports scored 1.000.
  All target brackets passed. There were 10,320 validated bucket selections.

| Batch | E1 R@30 at 50K, MQ test | E1R R@30 at 50K, MQ test |
|---:|---:|---:|
| 0 | 99.9300% | 99.9467% |
| 1 | 97.2533% | 98.4267% |
| 2 | 90.9567% | 92.9467% |
| 3 | 81.8500% | 88.0600% |
| 4 | 74.6500% | 85.1633% |

This is one of four MQ windows. The frozen confirmatory contrast still
requires all 20 batches. Cross-engine equivalence has yet to be assessed.

## Remaining Shift MQ windows, 25 November 2026

The first-window gate released three immutable stages using the same pinned
release, planner, corpus, queries and reference. The cluster accepted jobs
25940231 (5–9), 25940232 (10–14) and 25940234 (15–19). Each requests eight AMD
CPUs, 64 GiB RAM, 65 GiB local SSD scratch and 24 hours. Full IDs, stage and
checksum records are in the submission manifest. Validate every archive
before pooling the four windows or advancing to Insert-only.

The full MQ analysis is available as
`python -m native.dli.experiments.analyze_r3_replication --postgres <four-verified-archives> --qdrant <verified-Qdrant-Shift-archive>`.
It verifies the Qdrant plan and E1 rows against their archive checksums
and verifies the regenerated MQ query bytes. The Qdrant archive preserves
the original query hashes in its plan. It does not contain the original
query file. The per-batch equivalence decision uses a paired Student t
90% interval with 999 degrees of freedom and strict ±2 pp limits. The
descriptive mechanism report includes live postings and physical slot
counts, with zeros included for allocated empty buckets. Its correlation
pairs the E1 minus E1R level-2 slot imbalance with the E1R minus E1
recall gain. Training time comes from the last window because it replays
the full prefix on one node. The other replay prefixes are excluded
from that total.

## Shift MQ primary complete, 26 November 2026

All four MQ windows passed remote and local archive validation and byte-for-byte
independent validator replay. Mean Recall@30 increased from **81.11% to 91.42%** at nominal 50K, a gain of **+10.31 pp** (paired 95% CI [+10.05, +10.57]). R3a is **supported**. 6/20 batches passed the ±2 pp per-batch TOST. Stream-wide equivalence was not established.
See the [complete Shift MQ results](../R3_SHIFT_MQ_RESULTS.md) for resources,
training cost, bucket imbalance, per-batch equivalence and analysis provenance.

## Insert-only first window submitted, 26 November 2026

[Job 25998622](https://my.metacentrum.cz/jobs/25998622.pbs-m1.metacentrum.cz)
covers batches 0–5, with 325,000 live vectors at the end. One node replays
E1, fixed-centroid IVFFlat, default HNSW and the separately labelled m=4
HNSW sensitivity arm in serial. All four schemas remain on disk. The job
uses the previously published release and pinned Insert-only plan. It
requests 8 AMD CPUs, 64 GiB RAM, 100 GiB node-local SSD and 24 hours. PBS
accepted it in q_1d. The 12.85 h model and 19.02 h stress projection are
from the frozen planning evidence, before any Insert-only primary data.

The corpus copy occupies 14.48 GiB. The four relevant index sizes from
the earlier pilots sum to 1.80 GiB at 190K rows. A linear extrapolation to
325K gives 3.08 GiB of indexes and approximately 9.1 GiB of generated WAL,
using the corresponding 5.30 GiB pilot sum. These are planning estimates
from separate pilot runs, with WAL generation distinct from retained WAL.
Under an illustrative four-tuples-per-heap-page allowance, four heaps at
325K require about 2.48 GiB before side relations. The SSD request leaves
room for training spools, container files, checkpoints and departures
from those estimates. Peak PBS usage in earlier control pilots was
35.28 GiB or lower, while the largest completed MQ window used 52.64 GiB.
The four-arm run is the first measurement of this combination at 325K.

Check the primary validator, resource evidence and default HNSW ef=30
distinct-live-ID requirement before releasing later windows. Re-estimate
later windows using the actual evidence from this run.

## Insert-only first window accepted, 26 November 2026

Job 25998622 was verified after Kerberos renewal. All 153 artifact hashes
and the independently rerun validator matched. Default HNSW ef=30
returned 30 distinct live IDs on all 6,192 test and validation queries
at that setting. See [first-window results](R3_FIRST_WINDOW_RESULTS.md)
for matched recall, observed resources and the Qdrant work comparison.
