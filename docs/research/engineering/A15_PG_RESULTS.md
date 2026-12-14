# A15-PG crash injection at 1M — final execution record, 14 December 2026

Frozen 11 December ([protocol and amendments](../architecture/A15_PG_A16_PG_PROPOSAL_2026-12-11.md)).
Sealed 26336463, W2 at 1M, base 18, interrupted batch 19 and follow-up 20.
**Independent recount agreed on 14 December 2026.** All 160 learned-arm and 32 HNSW attempts passed recovery checks. The final column counts only proven interruptions.
The first job in each learned pair covers insert, delete and VACUUM, the second publication and checkpoint.

| Arm | Seed | Jobs | Passed attempts | Proven mid-statement by point in the above order |
|---|---|---|---|---|
| E1 | 20261215 | 26476056–57 | 40/40 | 7, 8, 8, 3, 8 |
| DLI-best | 20261216 | 26476058–59 | 40/40 | 7, 7, 8, 8, 8 |
| CLI | 20261217 | 26476060–61 | 40/40 | 6, 8, 8, 8, 8 |
| C-CLI | 20261218 | 26476062–63 | 40/40 | 7, 8, 8, 0, 8 |
| HNSW | 20261219 | 26494423–24 | 32/32 | 7, 8, 8, N/A, 8 |

Each applicable point schedules eight attempts. E1 had one insert after completion and five
unreached publications. DLI-best had one unproven insert and one unproven delete, CLI two
unproven inserts and C-CLI one unproven insert. All eight C-CLI publications were unreached,
so this experiment does not demonstrate crash recovery inside C-CLI publication.
The two quota-interrupted classifications (26476060 and 26476063) were regenerated from
complete trial records as recorded in the manifest. The original files remain evidence.

Both matched-VACUUM archives passed checksum verification and both trial logs end in PASS.
HNSW 26494423 passed 24 checks. One insert kill lacked proof of interruption inside the statement.
HNSW 26494424 finished in 03:53:40 with exit 0 and verified archive checksums. The terminal
message counts 16 scheduled slots. Its ledger contains eight proven checkpoint interruptions
and one publication N/A marker. Only eight trials count. The earlier unvacuumed 26476064 (five trials) and
26476065 (one trial) hit the 24-hour limit. These partial attempts are excluded.
[Archive hashes](../EVIDENCE_INDEX.md). **Integrity limitation:** archives 26476060 and 26476063 have no job-time `SHA256SUMS` (the quota failure
also stopped that write); post-hoc manifests (14 Dec) freeze their current state. The [independent recount](A15_PG_CROSS_CHECK_REQUEST.md#agreement-14-december-2026)
matched every class count across 24 applicable cells. Of 192 attempts, 172 proved interruption,
one completed before the kill, six lacked proof and 13 never reached the target.

### Classification rule clarified on 14 December 2026

The watcher sets `mid_statement` when it sees the target statement still running before
it issues the kill. The statement can finish in between. Publication hooks also set this
flag at a chosen point between statements in the publication transaction. The flag alone
cannot establish when the kill landed.

Apply the [driver](../../../native/dli/experiments/a15pg.py) rules in order.

1. No kill means **not reached**. For a killed checkpoint, more starts than completions
   proves interruption. Otherwise the checkpoint kill is **killed, not proven**.
2. For other kills, **a committed xid takes precedence over WAL written** and gives
   **kill after completion**. An aborted, never-durable or future xid gives **mid-statement proven**.
3. Only if the xid checks are inconclusive does `mid_statement = true` together with
   positive `wal_bytes_in_statement` give **mid-statement proven**. Otherwise record **killed, not proven**.

The independent evidence derivation reproduced 191 of 192 classifications using the shorter
rule in the original request. In E1 insert trial 7 (26476056), the watcher saw the insert
running and recorded 30,369,960 WAL bytes, but xid 1202 committed. The recorded class
**kill after completion** stands. This clarification changes no code, counts or decisions.

## 2. Checks (after the crash; after the completed batch and the next batch)
Per trial: server recovered; census (after the crash recorded or its refusal noted; after maintenance required);
live set through the index at the exhaustive knob = heap; exhaustive 30 best distances = brute force on the 1,000-query
panel (|Δ| ≤ 1e-4); HNSW control: no phantom ids (recall recorded).

## 3. Failures
Any failed trial stops its arm (frozen pass rule) and goes to the author with its record and a failing local fixture.

## 4. Limits
One plan and seed per arm. A passed check without a proven interruption does not demonstrate mid-statement recovery.

## Rehearsal (local, not a result), 11 December 2026
Sealed build 26336463 (`vector.so` `9cf5bbcb…` checked), synthetic plan `tools/make_a15pg_fixture.py --rows 200000
--delete-fraction 0.25` (batch 0: 120,000 inserts; batch 1: 40,000 inserts and 50,000 deletes; batch 2 likewise),
base batch 0, 20 queries, `shared_buffers=2GB`. Classifications recomputed with the final rule (a never-durable xid
counts as an aborted transaction).

| Arm | Kill point | Proven | After completion | Not proven | Not reached | Passed |
|---|---|---:|---:|---:|---:|---:|
| DLI-best | insert | 8 | 0 | 0 | 0 | 8/8 |
| DLI-best | delete | 6 | 0 | 2 (killed before the DELETE assigned an xid or wrote WAL) | 0 | 8/8 |
| DLI-best | vacuum | 6 | 0 | 0 | 2 | 8/8 |
| DLI-best | publication (after export, native call, after training) | 8 | 0 | 0 | 0 | 8/8 |
| DLI-best | checkpoint | 0 | 0 | 2 (every started checkpoint had completed) | 6 | 8/8 |

**Checkpoint point: not hit reliably in the rehearsal.** The driver keeps issuing CHECKPOINTs while the batch runs, but
on this machine `/tmp` is an in-memory filesystem and a checkpoint completes within the watcher's 5 ms poll; no trial
landed inside one. At 1M all five arms reached the checkpoint point in every attempt.

**Rehearsal, all arms (11–12 December 2026; same fixture; final driver delays: delete 20 ms, VACUUM 50 ms, CLI
publication 20 ms).** Every trial passed every check. Proven mid-statement kills per kill point:

| Arm | insert | delete | vacuum | publication | checkpoint | trials passed |
|---|---|---|---|---|---|---|
| DLI-best | 8 | 6 (2 not proven) | 6 (2 not reached) | 8 | 0 (2 not proven, 6 not reached) | 40/40 |
| E1 | 8 | 7 (1 not proven) | 6 (2 not reached) | 3 (5 not reached) | 0 (6 not proven, 2 not reached) | 40/40 |
| CLI | 8 | 8 | 8 (rerun at 50 ms; 0 at 1 s) | 7 (1 not reached) | 1 (7 not proven) | 48/48 |
| C-CLI | 7 (1 not proven) | 8 | 8 (rerun at 50 ms) | 0 (no publication in the fixture's trial batch) | 1 (6 not proven, 1 not reached) | 56/56 |
| HNSW (control) | 8 | 8 | — | — | — | 18/18 (stopped after 2 vacuum trials) |

**Historical local controller only, superseded for the 1M run.** the HNSW control's controller (`BatchApply`, as in F-PG) runs no VACUUM and has no
publication; those points can only be "not reached" for HNSW, at 1M too. **Checkpoint:** hit rarely here (in-memory
`/tmp`); the 1M counts decide. **C-CLI publication:** its maintenance did not publish in the fixture's trial batch.
