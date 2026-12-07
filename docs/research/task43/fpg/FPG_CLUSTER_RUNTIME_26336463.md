# Cluster-built combined runtime — 26336463

**PASS for build/artifact admission; native batch smoke pending.** PBS exit 0, walltime 00:01:03. PostgreSQL 18.6 and all native components were built on compute-node scratch inside the pinned R3 glibc-2.43 image. The exact recipe/source stage is recorded in `task43/fpg/FPG_INTERACTIVE_RUNTIME_26336124.md`. No WSL executable/library is included.

The checksum manifest passed. The independent archive-admission script checked required build/install logs, versions, all declared artifacts and 75 native executable/shared-library entries. The small receipt `../../FPG_CLUSTER_RUNTIME_26336463.json` has SHA-256 `ecf656ba0141ecfa450ccbf09aba3e7c01108a576cd112be61f90c93544db902`; it includes the complete per-binary required GLIBC symbol versions. The archive is `$ROOT/a10-20261202/fpg-build-26336463.pbs-m1.metacentrum.cz/` and is now read-only.

| Batch output | SHA-256 |
| --- | --- |
| runtime.tar.gz | `48b51ab1bea516a0f6a286c05b55ee7b46f8f290617bffe4db50595629800e5d` |
| binaries.sha256 | `d0fae1fa67ef37eb920388c1cf987dbffc45eaf3b956ccecb20b6fd7db795017` |
| GLIBC requirement receipt | `4aaa053727669aa7227b9e79c51c0c6731cd5f12e78650737728133cf922ccbf` |
| vector.so | `9cf5bbcbe636a136a53234ed961ca4269d1c5dba62e9982e7ff7f0808a1690cf` |
| lmi.so | `8c490536f5f598322a2a6aff370e50d51ae1287a1812736f7d56c506402ba5bc` |
| task43_counter.so | `c0a2cfc1b06163495584bf0ec53bc56b5004ccbe1ec31f2ba9f9430f968a4402` |

The combined vector.so is byte-identical to the manually tested build. The two small helper libraries have different hashes and are admitted under the batch receipt, not silently equated with the manual copies. Native smoke must validate this complete artifact set before experimental use.

## Smoke submitted

Job `26336500.pbs-m1.metacentrum.cz`, source d91aaaa (pushed), stage `$ROOT/a10-20261202/fpg-cluster-smoke-d91aaaa/`, input-manifest SHA-256 `a411e3b7edef1ab3d8078a50da9354308c347a1537bc71b62ebe5f749df90832`. All seven staged hashes passed before submission from that directory. Request: 8 CPUs, 96 GB, 20 GB scratch, 15 minutes. It uses this **batch runtime**, the same pinned image, and trainer archive `01989fc1d5294c5b4abbc78f450f909d6b57298495b5942bc05d51c26a4391f0` from the admitted CLI Python/wheels.

Required gates: initdb/start, vector/lmi/dli/cli extension/GUC checks, four-arm 2K exact SQL/counters, CLI DEDRIFT and C-CLI publication, three-batch W1/W2 streamed E2E and its completeness audit. Every server stops before output checksums. Outcome pending. The timing rerun of 26327337 will use the same verified batch runtime only after this smoke passes. No primary rows have been read.
