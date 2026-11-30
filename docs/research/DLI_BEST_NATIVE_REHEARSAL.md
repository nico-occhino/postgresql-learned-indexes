# Native DLI-best release rehearsal, 27 November 2026

**Local gate passed.** Each scenario replays batch 0 of the frozen
Phase 3 1M plan. Every validation query has a stored-halfvec exact SQL
reference. These checks admit the prepared release for the validation
pilot when its scheduler priority is reached.

| Scenario | Panels | Validated rows, both arms | Lowest full-search Recall@30 against stored gold | Lowest against raw-source gold |
|---|---|---:|---:|---:|
| Insert-only | val | 1,152 | 1.000 | 1.000 |
| Constant-R | val | 1,152 | 1.000 | 1.000 |
| Shift | mq_val, ids_val, ood_val | 3,456 | 1.000 | 1.000 |
| Total | | 5,760 | | |

Stored-representation gold uses the PostgreSQL halfvec scorer and
deterministic ID tie breaking. E1 and DLI-best both matched it at full
search for all observed rows, raw and with boundary ties excluded.
The native proportional router matched the offline allocator's
selected buckets and scored-vector work on each treatment row.

The batch-0 results have limited coverage of drift and churn. Constant-R's
batch 0 precedes its first deletes. Separate native gates exercise
threshold rebuild and consolidation across those mechanisms and WAL
recovery. This rehearsal establishes no end-to-end work benefit or
late-snapshot gold result. Qdrant's original criterion-3 failure under
raw Float16 gold remains part of its recorded pilot verdict.

## Provenance and reproducibility

- Native code revision 9fc5b7d96d0542c4bee225a01099be489b0d90f5.
- Pilot code/validation f363072d276de4c35b0196c3b1c633b27b3241a2.
  Exact same stored evidence was revalidated with that revision.
- Release vector.so SHA-256
  942be0a8b9466b334d2291baf2aaa3656b4fd8d3b607d658298eb7fe850f3400.
  Built without the fault-injection macro and checked for its GUC strings.
- Insert-only used the verified job 25998622 plan; Shift used verified
  R3 job 25910367. The trigger study's separate fresh-Shift seed was
  rejected at input validation when initially tried for the Shift rehearsal.
  It produced no replay rows. Constant-R regeneration matched all 86
  frozen input hashes from Qdrant job 25859940.
- 41 engineering offline tests passed. The native/corruption suite
  emitted 31 PASS markers. All four recycle modes and the 125K restored
  database passed. Focused suites passed E1-off evidence identity against
  the prior release, interrupted consolidation and rebuild, committed WAL
  replay, and atomic live-population updates through interrupted VACUUM.
- Windows Research-Results/2026-11-27-dli-best-native includes calibration
  evidence, exact references, work rows and validation. Manifest SHA-256
  7946633db0ed67c320e172002580fc55722daeba4ab9bd26fea04571fc92b0e3.
- New immutable MetaCentrum template
  stage-dli-best-f363072.OhgPxmnX was checksum-verified.
  DEPLOYMENT.SHA256 digest
  ba2789819d413a0bd9f46bfd5b3b0c125fb726c491589ab093c3d4c3f7997c69.
  The template uses the exact published pilot code and new release
  binary. Its inherited numerical runtime and Phase 3 references
  were verified from the original immutable deployment.
- Pilot admission and release order are governed by the
  [published preregistration](https://github.com/nico-occhino/postgresql-learned-indexes/blob/f363072d276de4c35b0196c3b1c633b27b3241a2/docs/research/PREREGISTRATION_DLI_BEST_NATIVE_PILOT.md).
  No PBS job was submitted from this stage at the checkpoint.
