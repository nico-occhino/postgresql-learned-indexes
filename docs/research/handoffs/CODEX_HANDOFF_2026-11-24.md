# Codex handoff: PostgreSQL DLI after the 10.12M replication (24 November 2026)

> **Historical working record (24 November 2026).** Kept for provenance; it does not describe the present state. Read
> [STATUS.md](../STATUS.md) for that and [README.md](../README.md) for the index.

You are continuing an MSc thesis research codebase as a senior engineer. The author
(the user) writes the thesis personally; you produce verified engineering and
experimental evidence, documents and analysis, not thesis prose. Work carefully,
fail closed, and report negative or inconclusive outcomes exactly as measured.

## 1. Where things are

- **Canonical worktree:** `~/work/postgresql-learned-indexes` (WSL), branch `feature/native-dli`.
- **Pushed engineering checkpoint:** `e99614a4f585cb61f091513e5494a12f48b78883`.
  The handoff update follows that checkpoint. At pickup, check
  `git status -sb` and `git rev-parse HEAD` in the canonical worktree.

- **Preserve history:** The legacy Windows CRLF stash is retained in the
  migration backup and at `refs/consolidation/windows/stash`. Keep PR #1/#2
  draft and unmerged. Preserve published history and keep this work off `master`.
- **Repository ownership:** Codex owns PostgreSQL in WSL. Keep GitHub as the shared
  source and use temporary worktrees for isolated work. See [AGENTS.md](../../../AGENTS.md).
- **Local environment (WSL):** `source ~/work/pg-dli-env/env.sh` gives PostgreSQL 18.6 +
  pinned pgvector 0.8.7 overlay runtime (`pgup`/`pgdown`), a venv pinned to numpy 2.2.6,
  faiss 1.11.0, torch 2.7.1+cpu, psycopg 3.2.13, and `inputs/` (10.12M corpus
  `f5868d6e…`, query file `1693d873…`, quality-10m inputs). Use disposable databases.
- **Verified at the release checkpoint:** 33 native and corruption checks,
  15 posting reuse and recovery checks, a 125K restore and WAL recovery,
  and 30 offline tests. A release rebuild from pushed source matched
  the tested binary bit for bit.

- **Qdrant reference repo:** `~/work/qdrant` (WSL), branch `research/dli-emma-path-20261120`,
  folder `research/dli/emma_path/` (`PHASE3_PREREGISTRATION.md`, `RESULTS_PHASE3_SHIFT.md`,
  `RESULTS_PHASE3_PARTB.md`, `RESULTS_PHASE3_DELETES.md`, `SHIFT_MECHANISM.md`,
  `DLI_BEST_RULE.md`, `phase3_plan.py`, `analyze_phase3.py`) and
  `research/dli/policy_replay/` (interim). Read only. Pin every reference file by commit
  and SHA-256 when you use it (the R3 preregistration already pins `phase3_plan.py` and
  `analyze_phase3.py`).

Read first, in this order: `docs/research/DLI_10M_QUALITY_RESULTS.md`,
`docs/research/architecture/AUDIT_2026-11-22.md`, `docs/research/architecture/POSTGRESQL_CORRECTNESS_GATE_2026-11.md`,
`docs/research/r3_replication/PREREGISTRATION_R3_REPLICATION.md` (especially operative §7),
`docs/research/r3_replication/R3_PILOT_RESULTS.md`, `native/dli/experiments/r3_runtime_evidence.json`,
then Qdrant `SHIFT_MECHANISM.md` and `DLI_BEST_RULE.md`.

## 2. What is established

- **10.12M replication (job 25859979):** PostgreSQL E1 needs 79,889 vectors scored at mean
  test R@30 = 0.90, **2.35×** [1.88, 3.19] Qdrant's matched static LMI (Qdrant E1: 2.40×).
  E1-vs-E1 work equivalence inconclusive (0.979 [0.802, 1.300]); no recall difference at
  any of ten budgets. Default planner still chose a sequential scan.
- **Ownership census:** about 42% of the 10M index (2,039,405 pages, deterministic across
  runs) is unreachable and outside the reusable pool, mostly superseded mutable buffers
  plus stale hierarchy/directory/model pages. Only sealed posting extents are recycled.
- **R3 pilots (validation panels only):** all three workloads verified. Late Shift timing
  pilot (job 25897055, batch 19, `mq_val`, 32 queries): R@30 at 50K 81.25% (E1) vs
  97.29% (E1R); about 75% fewer vectors at 0.90 with E1R; E1R maintenance 4.41× longer.
  Projected Shift walltime: 20 batches 67.6 h, so four 5-batch windows per panel
  (0–4, 5–9, 10–14, 15–19) at about 17.8 h each with 20% contingency.
- **Qdrant:** Shift MQ test E1R − E1 = +11.44 pp [11.20, 11.68] at 50K; Insert-only
  +0.54 pp. Level-2 max/mean bucket size about 15.7× under reuse vs 2.1× with retraining
  at the final snapshot, tracking the recall gap. DLI-best (E1 + vacuum + consolidation
  ρ = 0.25 + calibrated allocation) is outside R3.

## 3. Non-negotiable rules

1. **Standing authorization, 2026-11-24.** The author approved freezing §7
   with its windows and Shift IVFFlat exclusion. Commits and non-force pushes
   to the feature branch and frozen submissions are authorized within 8 CPUs,
   192 GiB RAM, 400 GiB scratch and 24 hours per job, with at most six author
   jobs queued or running. Order is local 60K R3b gate, Shift MQ, Insert-only,
   then Shift IDS/OOD and Constant-R. Stop the affected workload on a correctness,
   parity, integrity or resource failure. One retry is permitted after diagnosing
   and documenting infrastructure failure. A second failure or design change
   requires author review. Preserve archives and PR state.

2. **Preregistration discipline.** Nothing in `../r3_replication/PREREGISTRATION_R3_REPLICATION.md` changes
   after primary data exist except as a dated amendment stating whether data existed.
   Thresholds, panels, grids and seeds are not tuned on test data.
3. **Native code changes reopen the correctness gate.** If `native/` changes, rerun the
   native suite, the correctness-gate runners and the recycle/restore suites; record the
   new `vector.so` SHA-256; the R3 binary must exclude debug fault hooks.
4. **Every MetaCentrum run:** new immutable stage from a pushed commit, `DEPLOYMENT.SHA256`,
   unique `runs/<jobid>/`, `COMPLETE`/`FAILED`, `ARTIFACTS.SHA256`, independent validator.
   PBS exit 0 alone is not acceptance. Copy archives to
   `~/work/research-results/postgresql/` (a new dated folder) and to the canonical
   repo's ignored `results/`, then verify checksums after transfer. Keep failed
   archives. Earlier external archives remain under
   `<local results folder>/`.
5. **Local first.** Any new code path is rehearsed locally through the same inner runner
   the container uses before it is staged.

## 4. Tasks, in order, each with its gate

### Completed gates and active primary

- **Freeze:** `c6dbf0cf92b1c69460f513c902035f73725c0818`, 2026-11-24
  10:18:41 UTC. §7 governs where earlier proposal wording differs.
- **R3b passed:** `593de58` includes the bucket census and actual scan
  purchase trace. The 60K fixture passed eight independent page reconciliations
  and 768 purchase checks. `888adc8` contains the primary runner and archive
  validator. See [engineering evidence](../architecture/ENGINEERING_LOG.md).
- **Shift MQ primary complete:** All four windows passed checksum and
  independent validation. E1R gained +10.31 pp at 50K. 6/20 batches passed the ±2 pp per-batch TOST. Stream-wide equivalence was not established.
  See the [primary results](../R3_SHIFT_MQ_RESULTS.md).
- **Insert-only first window:** PBS job 25998622 covers batches 0–5 with
  all four frozen arms. Validate the archive, the distinct-live top-30
  requirement at default HNSW ef=30 and the observed resource envelope
  before staging the later windows. See [the checkpoint](../r3_replication/R3_PRIMARY_CHECKPOINTS.md).
  If Kerberos reports `Key has expired`, the author renews it using `kinit`.
- **Separate Shift diagnostic:** Replaying Qdrant's publication boundaries
  in PostgreSQL matched the aggregate topology at batches 10–12. At batch 11
  the 32-query validation recall gap narrowed from 22.50 to 0.21 pp.
  See [the replay](../r3_replication/DLI_SHIFT_TOPOLOGY_REPLAY.md).
- **Separate policy study:** The [8× imbalance trigger protocol](../trigger/PREREGISTRATION_DLI_IMBALANCE_TRIGGER.md)
  is recorded before independent stream outcomes. The [native and CLIP preflights](../trigger/DLI_IMBALANCE_TRIGGER_PREFLIGHT.md)
  passed. The full policy comparison and operational timing remain pending.
- **Separate engineering branch:** `engineering/dli-planner-20261124`
  at `b8fcd24` contains opt-in training outside the write-blocking
  transaction. Keep this worker separate from R3's pinned code. The
  lock attribution and local evaluation are in
  [the engineering report](https://github.com/nico-occhino/postgresql-learned-indexes/blob/b8fcd242057ec51f010f9846e5f874fec02bc78d/docs/research/DLI_RELATIONAL_INTEGRATION.md) on that branch.

### Task 4 — Analysis

- Port Qdrant `analyze_phase3.py` (pinned hash) with known-answer tests that reproduce
  Qdrant's own Shift numbers from its rows (+11.44 pp at 50K), as was done for the 10M
  study (`tests/test_temporal_quality_analysis.py`). The R3a implementation at
  `e99614a` already reproduced +11.4425 pp [11.2018, 11.6845] on Qdrant job
  25859944.
- R3a: equal-weight mean over the 20 batches of the paired MQ test R@30 difference at
  50K, 10,000 resamples, seed 20261121, plus the sensitivity CI across batches. R3b
  descriptive correlation of the level-2 imbalance with the recall gap. Cross-engine
  equivalence per batch by the frozen TOST rule.
- If the mechanism reproduces, write a design note (not a run) for an
  imbalance-triggered retraining rule, with always-retrain (E1R) as the recall ceiling and
  E1 as the floor, applicable to both engines.

### Task 5 — Conditional 10.12M same-node baseline (separate preregistration)

Only after the Insert-only primary passes and a resource projection fits: final-snapshot
E1 vs pgvector IVFFlat vs HNSW on one node, at matched recall: latency, build time, WAL,
physical size. pgvector indexes are bulk builds, so this answers a final-snapshot
question only. Write and freeze its own preregistration before data. Standing authorization
covers one run after the Insert-only gates and resource projection pass.

### Deferred native milestones (not before R3 primaries)

1. Buffer/metadata page reclamation with per-kind ownership and retirement evidence
   (correctness gate defect 1), then crash/reader fixtures; target: unclassified pages
   equal the protected fallback only.
2. `amcostestimate` so the default planner chooses the index at validation-selected
   budgets.
3. Filtered search: fixture measuring underfill at fixed selectivities; decide between
   documented underfill and reuse of pgvector 0.8 iterative scans.

## 5. Output expectations

- Small, verified commits with clear messages (end with your attribution line if the
  author's tooling requires one). Update `../architecture/ENGINEERING_LOG.md` per milestone.
- At each gate: a short status in the conversation listing what was verified (commands,
  hashes, counts), what failed, and the exact decision the author must make.
- Never claim a result the archive does not support. "Inconclusive" and "not supported"
  are results.
