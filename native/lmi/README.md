# Native LMI integration, stage 1

Stage 1 establishes a PostgreSQL 18 extension with a separately registered `USING lmi` access method and `lmi_cosine_ops` operator class. Its candidate source is a single exhaustive IVFFlat list. This is the deterministic reference path for the later frozen router. It has no trained model, selective candidate generation, or ANN performance claim.

## Follow the SQL path

```sql
CREATE EXTENSION vector;
CREATE EXTENSION lmi;
CREATE INDEX sample_lmi ON sample
  USING lmi (embedding lmi_research.lmi_cosine_ops) WITH (lists = 1);
SELECT id FROM sample ORDER BY embedding <=> '[1,0,0]'::vector LIMIT 5;
```

The example assumes a logged table with a `vector(3)` column. The order-by operator connects the planner's pathkey to the index access method. The native handler gets pgvector's callback table and substitutes the build and option guards. pgvector stores normalized vector values and heap tuple identifiers in its list pages. The scan scores and sorts that list, then sends TIDs to PostgreSQL, which fetches visible row versions and applies predicates. SQL LIMIT counts surviving rows. In particular, rollback visibility follows PostgreSQL's snapshot and heap rules, even if an aborted insert left a physical index entry.

The single list makes the candidate set exhaustive for indexable vectors. NULL and zero vectors are excluded by the inherited cosine policy. The scoring kernel uses normalized values. Do not assume bit-identical arithmetic or equal-distance tie ordering against an exhaustive evaluation of the SQL cosine operator. The fixture uses separated scores and compares ordered result IDs.

## Reuse boundary

- `lmi.c` loads the pgvector 0.8.7 handler and reuses its build, scan, insert, vacuum and WAL callbacks. The separate catalog identity leaves ordinary pgvector indexes unchanged.
- Explicit `WITH (lists = 1)` prevents a default list count from changing candidate semantics. The initial supported build is regular, serial and logged. Existing callbacks are reused as a unit, including their physical format. The dynamic handler is a private implementation dependency. Pin both PostgreSQL major 18 and the pgvector library to the tested combination. The extension checks the installed SQL extension version at installation, so an administrator must avoid an independent binary or extension upgrade.
- The next slice must put assignment and query bucket selection behind a consistent router contract. Replace the callback handoff with an owned implementation at that boundary before changing the on-disk format. Bind model bytes, numerical contract, bucket directory and postings to one relation generation. Start with golden logits, tie tests and an exhaustive control. Existing smoke results do not validate future code for crash recovery, concurrent writes, or filtered approximate recall.

## Reproduce

Run the Ubuntu 26.04 WSL harness from the project root using Bash:

```bash
bash native/lmi/tests/run_wsl.sh
```

It downloads authenticated Ubuntu packages for PostgreSQL 18.6 into a private temporary directory, extracts them without installing system packages, and builds pgvector from revision `f37c13f68b57d2c3472b2214fbcff699d6d34876` plus this extension. The test database listens on a private Unix socket, with TCP disabled. The script stops its server and leaves the printed scratch path and log available for inspection. The exact Ubuntu package version must still be available to reproduce this command.

For Windows, use an x64 MSVC developer shell with PowerShell. PostgreSQL 18 server headers and import library, plus the pgvector 0.8.7 DLL and SQL files, must be installed.

```powershell
.\native\lmi\build_windows.ps1 -Stage C:\local\lmi-stage
.\native\lmi\tests\run_windows.ps1 -Stage C:\local\lmi-stage -Scratch C:\local\lmi-tests
```

The test runner restricts the new cluster to loopback with an ephemeral SCRAM password. The staged files are resolved using session settings. On this machine MSVC compiled the DLL, but Windows Code Integrity blocked the existing pgvector DLL (event 3077, loader error 4551) before the LMI extension could load. The WSL path verifies runtime behavior without modifying Windows policy or using the research database.

## Verified on the first slice

PostgreSQL 18.6 and pgvector 0.8.7 on WSL executed `Limit → Index Scan using lmi_fixture_idx` with the cosine order-by. The smoke script asserts the plan and ordered results against a pre-index oracle. It also checks missing/unsupported list count, rollback, committed insert, non-indexed-column update, delete/VACUUM, REINDEX, empty build followed by insert, and clean restart. The plan is deliberately encouraged with session-local `enable_seqscan=off`. No assertion is made about ordinary planner preference, crash replay or concurrent maintenance. Four pre-existing Python baseline unit tests also passed.
