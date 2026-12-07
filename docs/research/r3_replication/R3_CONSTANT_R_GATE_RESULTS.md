# R3 Constant-R primary windows: archive gates

**3 December 2026: all three windows passed their integrity and independent-validation gates.** This note reports gate evidence only; it does not analyze recall, work or latency.

| PBS job | Batches | Exit / walltime | Archive manifest SHA-256 | Independent validation SHA-256 | Cleanup audit SHA-256 | Audit rows / retries / unresolved mismatches |
|---|---|---|---|---|---|---|
| 26249136 | 0–6 | 0 / 04:26:08 | `ab51369281373a82f80ffa4d8ab4b4bc316e21ea762ed1b899c1b2b2020fb255` | `843df422d044bd01637d6f04cc6a9c6217479a14ad662822273aa2fa55c30cb2` | `ab1819e4b598358dec6f3732690809e1aa9ba07c70cd7fd8b9bb517a41203ecd` | 6 / 0 / 0 |
| 26249139 | 7–13 | 0 / 04:06:10 | `2223320ece40bbe388562aae92130b2d79d4e158b86c3d55939ba9a546b069be` | `f79bead391e7b339b131ed2dd4a6153f4f459ad025e86e591d9adc32cdd70649` | `67ec7c90e9c9ee66d823bee59ab8533bf608e73d7d7f49d10bfa67fbbcb9525f` | 13 / 0 / 0 |
| 26249140 | 14–20 | 0 / 06:21:53 | `ac7aad879dde69c2f660b91f60c4079d271f1208789845757498d65f1151119c` | `2ebb824c796809095f177ae691c7bf9fe69315c33459d7e8ae2c8b42e9b1a5d1` | `c44714cec61e57e6e03e70ee2e91e9f8488476e143ec6745c0a05670cea00b15` | 20 / 1 / 0 |

Each audit covers the full replay prefix, not only its measured window. The independent validator checks one audit per delete batch, post-cleanup parity, the one-retry rule, live-ID ledgers, archived exact and full known answers, named index and exact scan plans, trace accounting and recall brackets. It produced 28 known-answer summaries per measured window, all passed. Every archive's `ARTIFACTS.SHA256` passed in place and the freshly regenerated validation JSON was byte-identical to the in-job `validation.json`. PBS reports above were independently retrieved using `qstat -xf`.

Source commit `cee9ea368ede47bd7bf25c20fd57838f6863baf8`; independent validator source SHA-256 `45f357e2d15811f5ca1128739c53c0360c56e54a9502314e14e862c5aebee1b0`. The cluster jobs used staged vector binary SHA-256 `d12671f7fe2226f318474f65d1bd2190285f963600619293c7cf9c1bf5e32164`; the pre-data local rebuild used `b90481e296672121dd6304bda640be252863cc7112cf604d562ac4390298eaff`. These binaries are not byte-identical. The in-job and independent archive gates establish evidence for the staged binary, within their tested scope; they do not prove all possible PostgreSQL lifecycle behavior.

The independent outputs and scheduler receipts are stored under the MetaCentrum project stage `r3-constant-independent-gates.FFWwcjVF`; raw runs remain there. The user authorized these three submissions. No retry or new PBS job was submitted during validation.

## Deviation requiring author decision — 4 December 2026

The pre-data correctness gate tested a local rebuild, SHA-256 `b90481e296672121dd6304bda640be252863cc7112cf604d562ac4390298eaff`, rather than the byte-identical staged job binary, SHA-256 `d12671f7fe2226f318474f65d1bd2190285f963600619293c7cf9c1bf5e32164`. This is a deviation in the pre-data evidence. The reported archive-gate acceptance rests on checks made by the staged runs and the independently replayed archive validator; it does not retroactively test the staged binary in the local pre-data gate. The author must accept or reject the deviation. Constant-R performance analysis remains on hold until that decision.

### Provenance check, 4 December 2026 — condition not established

The staged release directory's `revision.txt` identifies `888adc8db5fa9349bb08656228be0c2fd80f395f`; the pre-data gate report identifies the same E1 release source. Comparing the two preserved pgvector build trees found all 98 C, header, SQL, control and Makefile inputs byte-identical. The preserved pre-data binary hashes to `b90481e296672121dd6304bda640be252863cc7112cf604d562ac4390298eaff`, and the staged release binary hashes to `d12671f7fe2226f318474f65d1bd2190285f963600619293c7cf9c1bf5e32164`. Both ELF compiler comments identify GCC Ubuntu 15.2.0-16ubuntu1.

This establishes matching inspected source files and compiler identification, not identical complete toolchains or build configurations. No attributable complete build logs or records of linker, PostgreSQL build flags and libraries for both binaries have been located. An ELF compiler comment alone cannot establish those details. Therefore the author's condition that source and toolchain match has not been verified. The conditional acceptance is not recorded as effective; Constant-R analysis remains stopped. No performance results were read.

### Author decision, 4 December 2026

The author accepted this deviation with disclosure after reviewing the matching release revision, 98 matching build inputs and GCC version. Linker, build flags and libraries remain unattributable for the local rebuild. The frozen Constant-R analysis and independent check may proceed; this acceptance does not establish binary or full toolchain identity.
