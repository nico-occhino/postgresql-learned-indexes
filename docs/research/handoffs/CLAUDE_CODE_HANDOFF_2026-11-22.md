> **Historical.** Superseded by [architecture/AUDIT_2026-11-22.md](../architecture/AUDIT_2026-11-22.md) and the verified retry record (job 25840511). Job states below are not current.

> **Historical working record (22 November 2026).** Kept for provenance; it does not describe the present state. Read
> [STATUS.md](../STATUS.md) for that and [README.md](../README.md) for the index.

# Temporal DLI checkpoint, 2026-11-22

This checkpoint supersedes the earlier handoff below. Work continues on
feature/native-dli. The active WSL SSH socket was
/home/nicoo/.ssh/metacentrum-control (master PID 501 when verified).
PBS job 25828252 passed its 5.5M gate. PBS job 25828450 returned Exit 2
after successful ingestion and shutdown because the published validator
rejected 10,120,191 as a command-line argument. The corrected local validator
passed replay of all 2,024 publications and three exhaustive audits.
Use [the updated resource report](../dli_10m/DLI_10M_RESOURCE_PLAN.md) and
[verified run record](../../../native/dli/experiments/verified_temporal_full10m_reclamation.json)
for the diagnosis, metrics and artifact provenance. The earlier handoff
is retained as historical context and its job states have been superseded.

---

# Claude Code handoff: temporal DLI reclamation and 10M run

**Prepared:** 2026-11-22 (Europe/Rome)

**Repository:** `C:\Users\nicoo\Workspace\Learning stuff\PostgreSQL-Learned-Indexes`

**Branch:** `feature/native-dli`

**Last verified repository HEAD and origin head:** `7eab03845d417d5915e8e9855a8172bd2d8c3207`

**Pull request:** [#2](https://github.com/nico-occhino/postgresql-learned-indexes/pull/2), open draft against `master`, not merged.

## Immediate mission

Continue the crash-safe, opt-in physical page reclamation work for PostgreSQL's native **temporal DLI**. The 5.5M MetaCentrum recycler gate job has now failed according to the user. Diagnose the actual failure from PBS accounting and the archived job output; do not guess from the older memory warning. Then fix the cause, rerun only the necessary validation, and advance the already-submitted conditional 10.12M temporal run only when its correctness and resource gates pass.

Do not confuse this with the accepted static LMI 10M benchmark. This temporal DLI campaign uses its own E1 hierarchy, per-level router training, and posting recycler. It is a lifecycle/resource experiment with three exhaustive SQL audits, not a matched-recall comparison using the frozen 3,162-bucket Qdrant static router.

## First action: recover MetaCentrum access and inspect both jobs

The previous SSH ControlMaster stopped responding on 2026-11-22. A read-only status attempt failed with `Control socket connect(...): Connection refused` and SSH authentication failure. No PBS data or run artifacts were retrieved in that attempt. Do not treat the prior known states as current.

From PowerShell, open a fresh interactive WSL SSH master and renew Kerberos at the remote prompt if requested. Enter credentials only in the terminal, never in chat or files:

```powershell
wsl.exe -d Ubuntu -- ssh -F /dev/null -M -S /home/nicoo/.ssh/metacentrum-control-20261122 -o ControlPersist=8h -o ServerAliveInterval=30 nico@perian.metacentrum.cz
```

At the remote shell, run `kinit` if needed, then `exit`. Confirm a noninteractive connection works before making remote changes:

```powershell
wsl.exe -d Ubuntu -- ssh -F /dev/null -S /home/nicoo/.ssh/metacentrum-control-20261122 -o BatchMode=yes -o StrictHostKeyChecking=yes nico@perian.metacentrum.cz 'hostname -f'
```

Inspect only the named jobs. Avoid `qstat -f` without a job ID; it can dump the entire cluster queue.

```bash
qstat -xf 25828252.pbs-m1.metacentrum.cz
qstat -xf 25828450.pbs-m1.metacentrum.cz
```

Capture `job_state`, `Exit_status`, `resources_used.mem`, `resources_used.vmem`, `resources_used.walltime`, `exec_host`, `comment`, `depend`, and the PBS `Error_Path`/`Output_Path`. Then inspect the failed gate archive:

```bash
gate=/storage/budejovice1/home/nico/lmi-metacentrum/postgresql-native-temporal-dli-20261121/runs/25828252.pbs-m1.metacentrum.cz
ls -lah "$gate"
tail -200 "$gate/job.log"
tail -100 "$gate/server.log" 2>/dev/null || true
tail -100 "$gate/workload.log" 2>/dev/null || true
cat "$gate/FAILED" 2>/dev/null || true
cat "$gate/COMPLETE" 2>/dev/null || true
tail -20 "$gate/resources.tsv" 2>/dev/null || true
```

Also inspect PBS's stdout/stderr paths from `qstat -xf`; the job wrapper may have failed before it created `runs/<jobid>`. Preserve all files first. Do not overwrite or delete the failed archive. Determine whether job `25828450` is still held on `afterok`, was canceled by PBS, or started. Do not submit a duplicate while either state is uncertain.

## Last known MetaCentrum submissions

Both records below are last known states from the prior session, not verified current states:

| Job | Purpose | Last observed state | Request |
|---|---|---|---|
| `25828252.pbs-m1.metacentrum.cz` | 5.5M E1 run using `recycle` allocator; resource/correctness gate | Running on 2026-11-21 around 22:44 PBS time; the user now reports it failed | 8 CPUs, 192 GiB RAM, 400 GiB node-local SSD, 12 h |
| `25828450.pbs-m1.metacentrum.cz` | Full 10,120,191-row temporal E1/recycler job | Held (`H`) on `afterok` for `25828252` on 2026-11-21 around 22:44 | 8 CPUs, 192 GiB RAM, 400 GiB node-local SSD, 24 h |

The 10M job is intended to start only if the gate job exits successfully **and** its own preflight passes. The full job's startup validator requires the gate archive checksums and independent publication replay, PBS and sampled cgroup memory both below 153 GiB, and at least 80 GiB sampled scratch free. Missing evidence fails closed before it copies the corpus or starts PostgreSQL. If the 5.5M job failed, PBS `afterok` should prevent a normal launch, but verify both jobs rather than assuming.

5.5M submission record: [`metacentrum_temporal_reclamation_level4_submission.json`](../../../native/dli/experiments/metacentrum_temporal_reclamation_level4_submission.json).

10M submission record: [`metacentrum_temporal_full10m_submission.json`](../../../native/dli/experiments/metacentrum_temporal_full10m_submission.json).

## Immutable staged inputs

- Gate deployment: `/storage/budejovice1/home/nico/lmi-metacentrum/postgresql-native-temporal-dli-20261121/stage-recycle-level4.FuqsxuxZ`
- Gate deployment manifest SHA-256: `878e3bf5c179743f08b5f7f5a62cd09a5c8a23279d8dadf46bcb98c394e7bff9`
- Full deployment: `/storage/budejovice1/home/nico/lmi-metacentrum/postgresql-native-temporal-dli-20261121/stage-temporal-full10m-c31eb20`
- Full deployment manifest SHA-256: `dc19e174b9ff0a0eda87feb76815b3cdde69e0ed9c047c905a4d4a21a3b15e24`
- Full source archive SHA-256: `b964b83886e5efb51f10216d613f12238961d31e155d49621befcf84d24deb96`
- Full PBS script SHA-256: `6b98eea94579c83236468c75bbb84ef8cfef3230db6a14fdaeac8d185eebf566`
- Full job source revision: `c31eb20a002eab6eb247997b05c95052d416c77c`
- Corpus: `/storage/budejovice1/home/nico/lmi-metacentrum/results/sisap23-matched-final-20261028-01/corpus.f16le`
- Corpus SHA-256: `f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5`
- Canonical format: 10,120,191 vectors, 768 dimensions, Float16 source (`halfvec` in PostgreSQL).

Recheck deployment and corpus hashes before a retry. The directories were made read-only after staging. Preserve them as immutable evidence; use a new unique stage directory if changing scripts or dependencies.

## Repository and Git safety

At last inspection, `git status` was clean and local `HEAD` matched `origin/feature/native-dli` at `7eab03845d417d5915e8e9855a8172bd2d8c3207`.

Recent milestones:

- `084b45cfc0cd31507620e3c2c520fbf7eb2bf5f3` — extension 0.7 opt-in WAL-backed sealed-posting-page recycler.
- `51ebbabaf8eeb565b48bbb214476f4a991510bec` — real 300K/1M paired experiment and archive validation.
- `d4970a543bbf09edc9a8514da29aebae5a18ac54` — 1M recycling verified and level-four deployment prepared.
- `c31eb20a002eab6eb247997b05c95052d416c77c` — full 10M temporal runner support, 191-row tail handling, fail-closed resource gate.
- `7eab03845d417d5915e8e9855a8172bd2d8c3207` — recorded and pushed the conditional PBS submissions.

Continue on `feature/native-dli`. Inspect `git status`, branch, log, remotes, and staged changes before any Git operation. Preserve the user's work. Do not reset, clean, amend, force-push, merge to `master`, or change PR/repository visibility. Use small verified commits; push to the existing branch and update draft PR #2 after a coherent milestone. Never include credentials, raw SISAP corpora, PostgreSQL data directories, virtual environments, or large run archives in Git.

## What is already verified

### Reclamation implementation

- DLI extension 0.7; physical temporal posting format remains v6. Recycler is opt-in (`recycle_postings=true`); append-only remains the control/default.
- Only sealed immutable posting extents are recycled. Metapage, model, directory, mutable-buffer pages, retained hierarchy levels, protected fallback pages, and unknown/unclassified pages remain protected or append-only.
- Retirement grants are transactional and tied to index relation, physical file, block range, source component, publication generation, and publishing top-level XID. The maintenance lock protocol serializes publication. A transaction cannot allocate grants retired by itself, including across multiple publications/savepoints.
- Reuse validates relation/component ownership and page CRC before WAL-protected overwrite. Ordered reservations preserve descending posting-chain block links. Rollback and flushed crash tests pass; no reliance on arbitrary page-byte undo.
- Physical file truncation has **not** been implemented. The recycler controls future growth; it does not return interior pages or shrink the index file to the OS.

### Correctness and scale evidence

- Stage A: debug-only fault injection exercised ten interruption cases, including a partial-extent retry; protected-model forgery was rejected; reader locks blocked publisher; old snapshots, updates, HOT-eligible update, savepoint behavior, VACUUM/TID reuse, REINDEX and crash/restart checks passed. Production build excluded test hooks.
- Stage B: restored 125K database; three new publications reused 1,004 blocks, preserved fallback and deeper levels, and passed immediate shutdown/restart.
- Stage C: 300K paired append/recycle runs. Both had 60 publications, 7 trainings, 53 reuse events, 35 plan checks and 14 exhaustive audits. All 4,140 ordered query lists and source/sample/model byte digests matched. Recycle: 346,320 blocks reused, 1.29 GiB final versus 3.94 GiB append, 67.1% lower physical size. WAL remained essentially equal.
- Stage D: 1M paired runs. Both had 200 publications and three exact ordered audits. Recycle reused 1,710,290 blocks, reducing final index from 16.77 GiB to 3.72 GiB (77.8%). Maintenance WAL was ~14.67 GiB in both. Restart and full census passed. These are growth-control results, not physical file shrinkage or query speedup.
- Prior append-only 5.5M job `25820777` passed correctness but reached 127.995 GiB cgroup usage under a 128 GiB request, recorded a memory-plus-swap diagnostic, used 181 GiB sampled work scratch, and generated 121.38 GiB cumulative WAL. This is why the current job uses 192 GiB and recycles pages; it does **not** predict the current failure cause.

Evidence and explanation: [`../architecture/DLI_POSTING_RECLAMATION.md`](../architecture/DLI_POSTING_RECLAMATION.md), [`../dli_10m/DLI_10M_RESOURCE_PLAN.md`](../dli_10m/DLI_10M_RESOURCE_PLAN.md), and [`verified_posting_reclamation.json`](../../../native/dli/experiments/verified_posting_reclamation.json).

## Latest code and tests

Commit `c31eb20` extends the resource pilot to the full corpus. It runs 2,024 complete 5K publications and inserts the final 191 rows into the mutable buffer after the last publication. The publication schedule replay yields 206 trainings and 1,818 router reuses, with learned-level counts `[0, 220000, 4400000, 5500000]`. These are deterministic schedule values, not full-run observations. The validator now accounts for a mutable tail and final index-size read.

The independent startup guard in `native/dli/experiments/validate_temporal_scale_gate.py` checks the gate job's completion marker, both checksum manifests, successful independent replay, final PBS state/exit status, sampled cgroup/scratch values, and PBS memory accounting. Thresholds: `<153 GiB` for both PBS and cgroup memory and `>=80 GiB` sampled scratch free. A sample gap, missing cgroup data, unavailable final qstat record, or malformed artifact intentionally causes a fail-closed result.

Last verified locally on 2026-11-21:

- `python .venv/Scripts/python.exe -m unittest discover -s tests -v`: 15 tests passed.
- `bash -n native/dli/experiments/run_temporal_level4.pbs` and `bash -n native/dli/experiments/run_native_resource_pilot.sh`: passed through WSL.
- `python -m native.dli.experiments.validate_temporal_resource_pilot results/temporal300k/reclamation-20261121-01/1m-recycle --expected-rows 1000000`: passed, 200 publications, three exhaustive score-order checks, zero tie permutations.
- Full 10M runner's conservative scratch floor plus its 32 GiB reserve: 313.27 GiB by arithmetic; actual runtime/peak is unknown.

## Next steps after reconnecting

1. Read the final PBS accounting and both job states. Download or inspect immutable logs from job `25828252`; do not state a cause until evidence shows it.
2. Classify the failure: scheduler/resource kill, walltime, node/storage issue, startup/deployment, database/native crash, correctness validator, or artifact-copy/checksum failure. Identify whether the `FAILED` marker or final qstat accounting is authoritative.
3. Inspect `25828450`. If held, leave it held while diagnosing. If it ran, inspect and preserve its archive before any retry.
4. Keep all failed artifacts. Write a failure report with job ID, source/deployment/corpus hashes, node/queue, Exit_status, memory/swap/scratch high-water, final log excerpt, and reproducibility limitations. Update submission manifests and resource-plan document with measured values only.
5. Choose the smallest safe next action. If failure is an implementation defect, fix and run the relevant local lifecycle/corruption tests before a new PBS job. If it is a resource threshold, adjust the allocation only from recorded evidence. Use a new job name/output path and a new immutable stage on retries; do not duplicate while old jobs may still run.
6. For the 10M job, only proceed if the current dependent job's gate actually passed. Check its `resource-gate.json`, corpus/deployment hashes, archive checksums, 2,024 publication replay, 191-row tail, three exhaustive plans/results, scratch samples, memory and final PBS status. Job completion alone is not benchmark success.
7. Run the local offline tests again, record the new commit, push the existing branch and update draft PR #2. Do not merge.

## Claude Code starting instruction

Read this handoff and the three linked research files first. Then inspect the actual branch/worktree and reconnect to MetaCentrum. The user reports a job failure; the cause and which dependent job ran are not yet verified because the SSH master expired. Diagnose from PBS evidence before editing or submitting anything. Preserve all existing artifacts and do not claim that the 10M resource gate passed until the recorded gate output proves it.
