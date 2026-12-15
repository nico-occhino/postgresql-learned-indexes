# A15-PG: request for independent check (14 December 2026)

**For the Qdrant session (independent analyzer).** Recompute the A15-PG classification counts from the raw trial
ledgers with your own code, commit your output hash, then compare. **Do not open `A15_PG_RESULTS.md`, the
primary recount JSON or the job's `classification.json` before your hash is committed.** Pass/fail engineering test:
agreement means identical counts per arm and kill point.

## Rules (from the frozen protocol, `architecture/A15_PG_A16_PG_PROPOSAL_2026-12-11.md` and its dated notes)
- One ledger row per trial in `run/trials.jsonl`: fields `arm`, `kill_point`, `trial`, `classification`, `pass`.
- Classes: `mid-statement proven`, `kill after completion`, `killed, not proven`, `not reached`; HNSW publication
  is one `not applicable` marker row (dated note of 12 December), not a trial.
- Report per (arm, kill point): number of trials, number with `pass` true, and the count of each class. Each
  applicable point has 8 trials.
- Optional deeper check: re-derive each row's class from its `evidence` and `killed`/`mid_statement` fields using the
  [ordered classification rule](A15_PG_RESULTS.md#classification-rule-clarified-on-14-december-2026).
  A committed xid overrides WAL activity. The watcher flag records observation before the kill.
- **Not part of the result:** HNSW 26476064 (5 trials) and 26476065 (1 trial), cut at 24 h on an unvacuumed base.

## Inputs (`$A10` = the campaign directory `lmi-metacentrum/a10-20261202` in the budejovice1 home)
| Archive (`$A10/…`) | Checksum manifest | sha256 of the manifest |
|---|---|---|
| `a15pg-e1-insert+delete+vacuum-26476056.pbs-m1.metacentrum.cz` | `SHA256SUMS` (job time) | `257122d5dec5ad798a083940e9ba309f62f2ca2798348d3f45b965bb082ac24e` |
| `a15pg-e1-publication+checkpoint-26476057.pbs-m1.metacentrum.cz` | `SHA256SUMS` | `0e99e25b4c03901392c3a0df0367f988fe60ba80bda01c8a82db4db7722384ad` |
| `a15pg-dli_best-insert+delete+vacuum-26476058.pbs-m1.metacentrum.cz` | `SHA256SUMS` | `7f8dfd1caa66b1b7e49b0d394df651b5cda92ad5d4b2710d093274b5de935d23` |
| `a15pg-dli_best-publication+checkpoint-26476059.pbs-m1.metacentrum.cz` | `SHA256SUMS` | `ba043a2aaf143a3a65e5972d8f5a50d7dbd1aae73b8829641c4ca246544ac3f2` |
| `a15pg-cli-insert+delete+vacuum-26476060.pbs-m1.metacentrum.cz` | **`SHA256SUMS.POSTHOC-2026-12-14`** | `248e71ccf2291b339851ce3d2c5d1a1be35ee4e10ecbfcc62e811b4c0828c2b2` |
| `a15pg-cli-publication+checkpoint-26476061.pbs-m1.metacentrum.cz` | `SHA256SUMS` | `0eda4e372a9cad16289eb415135f87a40fb2aa7f7b57f3ed40f8df94759991c0` |
| `a15pg-ccli-insert+delete+vacuum-26476062.pbs-m1.metacentrum.cz` | `SHA256SUMS` | `cae1b49ca0dd5a6d0ed3cc6d6914f9256c19cb6d65e9a7ef8fa0b6aa6c5a8208` |
| `a15pg-ccli-publication+checkpoint-26476063.pbs-m1.metacentrum.cz` | **`SHA256SUMS.POSTHOC-2026-12-14`** | `3c343d99a2a9b67cfcf0aa595df3f61cabcc357eb17871b04e0c483fb2080973` |
| `a15pg-hnsw-insert+delete+vacuum-26494423.pbs-m1.metacentrum.cz` | `SHA256SUMS` | `af6f66f67308d84d9cf4654bfd693e525ad758707c6bf244d8911239f122ef14` |
| `a15pg-hnsw-publication+checkpoint-26494424.pbs-m1.metacentrum.cz` | `SHA256SUMS` | `6f9cc09828b0f5441b33b4d6cda3998c953d915349d1f5063759124a0cf0b22e` |

**Integrity limitation.** 26476060 and 26476063 hit the budejovice1 storage quota at the end of the job (12 Dec,
about 17:15 UTC): both the final `classification.json` and the job's `SHA256SUMS` failed to write. Their
`trials.jsonl` were complete (last write 18:13 and 17:48 local, before the failure) and were never modified. The
`classification.json` was regenerated from them on 12 Dec (marker `classification.REGENERATED.txt`). The checksum
manifests for these two archives were created after the fact on 14 Dec and only freeze the current state; they are
not job-time hashes.

## Primary side
Recount from the raw ledgers by the PostgreSQL side (14 Dec, after verifying the eight job-time manifests):
`lmi-metacentrum/a15pg_recount_primary.json` in the brno2 home, sha256
`1a55134cf491b2d72a4e022e57063b4b7d000be2c561fe641ab9224db9bb8b95`. It agrees with `A15_PG_RESULTS.md` in every cell.
**Independence note:** the PostgreSQL side (Claude) wrote the A15-PG driver and its classification rule, so the
primary recount is not independent of the driver; the Qdrant side's check is.

## Agreement, 14 December 2026

**AGREE.** The Qdrant side committed `a15pg_recount.py` at `1347db751` and
`a15pg_recount_qdrant.json` at `cc74e9c7e` before opening the primary recount.
The peer output SHA-256 is `69181d7c605f6690bae200069187b828df838b3edfbcb7e6ba82d62fb96af249`.
The reviewer had seen pass totals in status messages but had not seen the class breakdown.

Both recounts match on trials, passes and every recorded class in all 24 applicable cells
(192 attempts, 192 passed). Both include one HNSW publication N/A marker. The primary
stores it in a zero-trial cell and the peer stores it separately. The peer verified all
ten manifests and all 118 listed files. The two post-hoc manifests establish integrity
only as of 14 December.

The separate evidence derivation matched 191/192 under the original wording, which
omitted committed-xid precedence. See [E1 insert trial 7](A15_PG_RESULTS.md#classification-rule-clarified-on-14-december-2026).
