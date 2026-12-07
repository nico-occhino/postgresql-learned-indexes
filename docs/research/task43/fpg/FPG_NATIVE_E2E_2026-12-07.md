# F-PG local native end-to-end gate — 7 December 2026

**PASS on the small synthetic validation fixture after one disclosed fixture-setting correction.** This establishes the driver path locally; it does not establish 100K coverage, primary readiness or a runtime projection. Source commit: `60c6545441c53f201b38157f89ad7b48c33f4a2f` (local, not pushed). No MetaCentrum job was submitted.

## First failure and correction

Attempt 1 stopped at W1 batch 0 HNSW: `2048 is outside the valid range for parameter "hnsw.ef_search" (1 .. 1000)`. The synthetic fixture had imported an unsupported upper setting. E1 and DLI-best had already passed their batch-0 oracle/coverage/request checks. The attempt's outputs and traceback remain in ignored `results/fpg-local-e2e-20261207/attempt1-output/` and `attempt1.log`. The correction uses 1000 in this synthetic fixture and adds a driver configuration regression rejecting HNSW values above 1000 before any SQL replay. No registered F-PG threshold, cap or primary grid was changed. Attempt 2 used a new database and regenerated deterministic fixture, and passed. No failed evidence was overwritten.

## Runtime and inputs

The runtime was copied from the isolated PostgreSQL 18.6 installation. The same pinned source components as `../../TASK43_COMBINED_BUILD_2026-12-06.json` were rebuilt: pgvector `f37c13f68b57d2c3472b2214fbcff699d6d34876`, DLI-best native overlay `75b23188974eaefe802a39299c4cc818401bc654`, and the accepted scan-counter overlays. A fresh socket-only cluster loaded vector 0.8.7, lmi 0.1 and dli 0.12. **Binary identity with the original census build is not claimed.** This rebuild matches the later accepted 6K trained-publication build: vector `a9726abf0bb2cbe74f8473a5e95a3f671a676cabfa8d488b31855e3396432fe7`, lmi `fbdf5f1130413605dcac25f4a10d824947ba7003077e5ec8982d2ed3033859c8`, task43_counter `1fe7ac927ee079c3a22fe6e42220cfd765998fe41e6ddef38d06730c36ea7064`. The original runtime's vector hash remained `7d0be7cb97dc9e098a6e8cd252e3a0a1d8c3d528f130e0c40d1fd7553e344add`. The disposable server was stopped and its cluster, socket and runtime copy removed.

`make_fpg_e2e_fixture.py` generates an A10-format synthetic plan with seed 20261207, 8,000 possible nonzero halfvec(768) vectors, three batches and one validation query. Batch 0 inserts 5,000 vectors; batches 1 and 2 insert 1,500 each. W2 additionally deletes 1,000 previously live IDs in each later batch. Both workloads have independent predicates at s=0.3 and s=0.01, stored-halfvec cosine gold and G1 ties, checksummed query/payload/update files and live-set hashes. No test panels exist. The fixture mode is explicit and bounded to 10K vectors; the default driver still requires complete 100K plans and the full registered validation panel set.

Both temporal arms published one trained model and retained the appropriate live posting census after W2 deletes. HNSW used strict_order and IVFFlat relaxed_order through the approved request primitive. Per workload: 48 measured requests, 24 sequential exact oracles, 24 passing high-work raw candidate coverage checks and 48 named Index Scan audits. All 96 requests passed eligibility and index-plus-rerank reconciliation. Rows expose `scored_total`, `recall30_g1`, `k_eff`, `elapsed_ns`, arm, batch, set and budget for analysis. Low-budget recall loss remains an observed outcome; only high-work coverage is an admission gate.

The independent small-fixture completeness/count audit passed and its derived JSON is `../../FPG_NATIVE_E2E_2026-12-07.json`. The audit JSON SHA-256 is `eb526e1d6db0fb88d558683d139f7a57c4deccfb7728707541146b3b166b61ac`. Raw engineering outputs remain ignored; only the small audit is tracked. This audit checks the complete expected row keys and counters, and it is not the eventual independent 100K archive validator.

## Batch wall seconds, including update/build, gates, warm-up and requests

| Workload / arm | Batch 0 | Batch 1 | Batch 2 |
| --- | ---: | ---: | ---: |
| W1 E1 | 3.664 | 0.310 | 0.592 |
| W1 DLI-best | 1.394 | 0.270 | 0.552 |
| W1 HNSW | 1.050 | 4.118 | 4.533 |
| W1 IVFFlat | 0.692 | 0.581 | 0.382 |
| W2 E1 | 1.581 | 0.488 | 0.515 |
| W2 DLI-best | 1.708 | 0.519 | 0.604 |
| W2 HNSW | 1.275 | 4.311 | 4.714 |
| W2 IVFFlat | 1.049 | 0.506 | 0.566 |

These are local fixture checks, **not estimates for 100K and not performance comparisons**. The audited run used two knob points per arm and one query per panel. The focused offline suite also passed; shell syntax and `git diff --check` passed.

## Proposed timing stage — submission requires authorisation

Stage: `$ROOT/a10-20261202/pg-fpg-timing-60c6545/`. Its six inputs passed `sha256sum -c` on MetaCentrum and were set read-only. Source commit above must be pushed before submission; no push is authorised at this checkpoint.

| Artifact | SHA-256 |
| --- | --- |
| `inputs.sha256` | `46d95d271499136547eba8c5d70d565472be74bf0d6889d2ba0324d516c82894` |
| `source.tar` | `2afa51d41797c8f257fd6d85e78948be09514f5455240a1515f97483354fd556` |
| `runtime.tar.gz` | `7b35955a81ae9f788f8bb8d523fb2ded58e7942fa45294b57d4042d1368f78dd` |
| `task43_filter_timing.pbs` | `8f4d8bd02fbb6803102cec383cf1065db2165f9f93660a8841598adaabe189f1` |
| `make_config.py` | `373a9dd601ceac239c092e721bf13121d57d1c3bfa443eb5dd4f036252fbb4db` |

Proposed request: **one job, 8 CPUs, 96 GB, 100 GB scratch, 4 h**, submitted from the stage directory. It uses both original 100K smoke plans (hashes independently rechecked), batches 0–1 only, the first validation query per registered selectivity, four arms and two explicit timing knobs. All original plan shape and input hash checks remain. Its output is labelled `projection_only`; it cannot produce a complete rehearsal verdict. The wrapper starts a private socket-only PostgreSQL cluster on node-local scratch, checks library hashes, stops it before sealing logs and retains failures. The 4 h request is a ceiling, not a measured projection. The resulting rates will price complete 100K rehearsal costs; primary grids and the F-PG freeze remain author decisions.

Before a full rehearsal: finish the independent archive validator, retain full ANN EXPLAIN JSON, validate whole-panel/batch completeness, and inspect measured coverage and runtime. Repeated multilevel publications, consolidation and broader delete histories are not established by this three-batch fixture. The 11 December checkpoint remains in force.

## Authorised timing submission

Following the author's go-ahead, branch `research/cli-postgresql-20261128` was pushed without force and the remote SHA verified as `486e27bfeeb4f22444da1ce95319a7aff4ca8cce`. The stage's six checksums and source identity were rechecked. Job `26327337.pbs-m1.metacentrum.cz` was submitted from the stage directory and verified queued in q_4h with 8 CPUs, 96 GB, 100 GB scratch and 04:00:00 walltime. This is the single authorised timing job; gate outcome and measured rates remain pending. No rehearsal or primary job was submitted.
