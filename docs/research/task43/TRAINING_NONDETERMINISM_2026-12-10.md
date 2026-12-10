# Learned-index training is not reproducible run to run — diagnosis, 10 December 2026

Prompted by the failed work check of the D-PG single-cluster rerun (manifest, 10 December). Diagnosis only: no
protocol, setting, grid or estimator is changed here; decisions are the author's.

## 1. What differs in D-PG
Rerun part 26424107 (DLI-best S = 2, queries 0–125; haldan11 + haldan4, EPYC 9555) against its original 26377790
(halmir24 EPYC 7543 + grogu6 EPYC 9454), same stage `dpg-main-d221716`, same `config-dli_best.json`:
- **The first trained model already differs**, on identical input: the batch-0 training record of each shard has the
  same export (`export_sha256`), sample (`sample_sha256`, `sample_order_sha256`), seed (43), threads (4), epochs, batch
  size and library versions (numpy 2.2.6, torch 2.7.1+cpu, faiss 1.11.0), but a different `model_sha256` (shard 0
  `d4e9f290…` vs `f4b95193…`, shard 1 `959f8e82…` vs `15b8adbc…`). From batch 1 the bucket census differs by one or two
  postings per bucket, and later models differ in turn.
- **Effect on the rows:** `scored_total` differs in 35,770 of 45,000 rows (ratio median 1.0000, range 0.846–1.153),
  most at low budgets; at the exhaustive budget only from about batch 13, by one or two postings, with identical
  answers; `recall30_g1` differs in 161 rows. The shard round trip is as expected (1.10 and 1.44 ms).
- The local D-PG rehearsal of 7 December found DLI-best exact across runs because its 8,000-row fixture never reached
  a training event with this variation; it did not test reproducibility of training.

## 2. Local reproduction (sealed trainer, no cluster)
The sealed trainer bundle of the stage (`trainer.tar.gz` SHA-256 `01989fc1…`; wheels torch 2.7.1+cpu, faiss 1.11.0,
numpy 2.2.6) installed in a local virtual environment; Intel Core Ultra 9 285H, torch CPU capability AVX2.
`tools/train_determinism_check.py`: a fixed 5,000 × 768 Float16 sample, production settings (10 buckets, seed 43), one
fresh process per training:

| Setting | Runs | Distinct models | k-means centroids |
|---|---:|---:|---|
| 4 threads (production), AVX2 | 8 | **3** (one of them 6 times) | identical in all runs |
| 1 thread, AVX2 | 2 | 1 (`de9d2d60…`) | identical |
| 4 threads, non-SIMD kernels (`ATEN_CPU_CAPABILITY=default`) | 2 | 1 (`dba850d6…`) | identical |
| 1 thread, non-SIMD kernels | 2 | 1 (`f92669e9…`) | identical |

**Cause:** the router network's training (torch) is not bit-reproducible: (a) with 4 threads, floating-point reduction
order varies between runs on the same machine; (b) even single-threaded, the model depends on the CPU kernel path
(AVX2 vs non-SIMD here; on the cluster, Zen 3 AVX2 vs Zen 4/Zen 5 AVX-512). Sampling and faiss k-means are
reproducible. Every seed is fixed; the variation is arithmetic, not random draws.

## 3. Consequences
- **D-PG rerun check.** Exact per-query work equality between two D-PG runs of DLI-best cannot hold with the staged
  code and settings (4 threads, mixed CPU models); it is not a placement effect and not a defect of the rerun. It would
  need 1 thread *and* one CPU model for every shard of both runs, which changes a setting (author's decision).
- **D-PG agreed cells.** Already true of the originals: every D-PG part built its own shard indexes, so the DLI-best
  S = 2 and S = 4 query ranges (8 parts each) were measured on independently trained models of the same stream, as
  disclosed for HNSW (dated note, 7 December); the work cells pool these. Each part's index is a complete, valid build.
- **F-PG split cells.** A continuation, resume or recovery window rebuilds its state by replaying the earlier batches,
  and retrains at every training event. 67 of 78 F-PG cells are split across windows (E1 12, DLI-best 13, CLI 13,
  C-CLI 13, IVFFlat 10, HNSW 6 of 13 each). Checked on W1 `test_ind_1` window pairs, the live data are identical in
  every shared batch (`live_sha256_u32le`, 19/19 for E1), but:
  - **E1 and DLI-best:** the replay's models differ from the first window's in every shared batch (DLI-best 0 of 19
    identical; E1 from batch 0), so batches after a split run on a different model history over the same data.
  - **CLI and C-CLI** (separate trainer, `native/cli/trainer.py`: seeded per event, 1 thread, interop 1, runtime pinned):
    the replay reproduces the models (CLI 8 of 8 batches; C-CLI 8 of 9, the exception a batch-8 model whose bucket
    census is nevertheless identical).
  - **HNSW:** different graph per build (unseeded levels; dated note of 7 December). **IVFFlat:** the ledger records no
    model; reproducibility of pgvector's IVFFlat build is not established here.
  Each window's batches are measured on a valid index maintained by the preregistered policy over the same data; what
  a split changes is the realisation of training noise. An uninterrupted run would be one realisation of the same
  noise (4-thread training is not reproducible within a job either), so a split does not bias a cell, but the E1 and
  DLI-best cells (and HNSW, IVFFlat) pool more than one realisation.
- **M-PG** evaluated one snapshot per arm, built once: unaffected. **Qdrant studies:** not examined here.

## 4. Options for the author (no action taken)
1. D-PG: fall back to option 1 now (work as agreed; latency as computed with the stall as a stated limitation), and
   disclose training nondeterminism for D-PG and F-PG as above.
2. D-PG: replace the exact-work check by a check that holds under training noise (dated note before any rerun data
   is used), e.g. per-batch W@0.90 of the rerun within the originals' interval, and release the held S = 4 parts.
3. D-PG: rerun with 1 training thread and one CPU model per part (a setting change; the originals' work cells would
   then not be reproduced either).
F-PG: a disclosure as in §3 needs no rerun; it should be a dated note before the F-PG analysis opens any data.

## 5. Update, 10 December 2026 (04:00 UTC): all 15 unheld rerun parts compared — the CPU generation decides
Work (`scored_total`, `recall30_g1`) of each finished rerun part against its original; CPU models from the node probes
(EPYC 7543 = Zen 3; 9454, 9474F, 9554 = Zen 4; 9555 = Zen 5); no rerun data used for any result.

| Rerun | Arm, S, queries | Rows | `scored_total` differ | recall differ | CPUs original → rerun |
|---|---|---:|---:|---:|---|
| 26424103 | DLI-best, 1, 0–250 | 90,000 | **0** | 0 | 9474F → 9474F |
| 26424104 | DLI-best, 1, 250–500 | 90,000 | **0** | 0 | 9554 → 9474F (Zen 4 → Zen 4) |
| 26424105 | DLI-best, 1, 500–750 | 90,000 | 46,687 | 14,000 | 9554 → 9555 (Zen 4 → Zen 5) |
| 26424106 | DLI-best, 1, 750–1000 | 90,000 | 46,699 | 14,473 | 9555 → 9474F (Zen 5 → Zen 4) |
| 26424107 | DLI-best, 2, 0–125 | 45,000 | 35,770 | 161 | 7543+9454 → 9555+9555 |
| 26424108 | DLI-best, 2, 125–250 | 45,000 | 35,348 | 98 | 7543+9454 → 9474F+9474F |
| 26424109 | DLI-best, 2, 250–375 | 45,000 | 4,195 | 28 | 9555+9555 → 9554+9554 |
| 26424110 | DLI-best, 2, 375–500 | 45,000 | **0** | 0 | 9554+9554 → 9554+9554 |
| 26424111 | DLI-best, 2, 500–625 | 45,000 | 4,211 | 58 | 9554+9555 → 9555+9555 |
| 26424112 | DLI-best, 2, 625–750 | 45,000 | 4,218 | 33 | 9555+9555 → 9554+9554 |
| 26424113 | DLI-best, 2, 750–875 | 45,000 | 35,664 | 113 | 7543+9555 → 7543+7543 |
| 26424114 | DLI-best, 2, 875–1000 | 45,000 | 35,716 | 225 | 7543+9454 → 9555+9555 |
| 26424123 | HNSW, 1, 0–1000 | 220,000 | 218,020 | 17,526 | 9474F → 9474F |
| 26424124 | HNSW, 2, 0–500 | 110,000 | 109,378 | 6,182 | 9555+9555 → 9554+9554 |
| 26424125 | HNSW, 2, 500–1000 | 110,000 | 109,290 | 5,813 | 7543+9555 → 9454+9454 |

Median shard round trip (`shard_client_ns − shard_server_ns`) 0.65–1.56 ms in every part except 26424113 (2.32 and
2.73 ms, all-Zen 3 halmir nodes) and one shard of 26424125 (2.12 ms).

**Revised reading of §2.** On the cluster, **DLI-best reproduces its work exactly whenever every shard runs on the same
Zen generation as in the original** (three parts, 0 differing rows, including Zen 4 models 9554 → 9474F). It differs
whenever a shard changes generation: little between Zen 4 and Zen 5 when it shows up in S = 2 (about 4,200 rows), much
more when Zen 3 is involved (about 35,000 rows), and strongly at S = 1. The run-to-run variation with 4 threads seen
locally (Intel Core Ultra, a hybrid-core AVX2 machine) did not appear on the AMD nodes in these parts; the dominant
cause on the cluster is the CPU kernel path, not thread timing. **HNSW** differs in almost every row even on the
same CPU model (unseeded levels, dated note of 7 December), so no HNSW rerun can pass an exact-work check.

**Revised options (author).** In addition to §4: 4. Rerun the held S = 4 DLI-best parts and any differing DLI-best
parts with each shard pinned to the original shard's CPU generation (or rerun everything on one Zen generation, and
then also replace the work cells), and replace the exact check for HNSW by a distribution-level check (dated note
before any rerun data is used). F-PG §3 is unchanged in substance: across windows on different Zen generations the
E1 and DLI-best replays train different models.
