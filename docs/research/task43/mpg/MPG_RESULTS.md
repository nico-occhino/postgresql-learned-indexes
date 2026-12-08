# M-PG memory-budget results (PostgreSQL, 1M) — skeleton, no results yet

**Status: skeleton.** M-PG is descriptive (no decision family). Its tables come from
`native/dli/experiments/analyze_task43.py mpg` through `tools/task43_tables.py` and are reported only after the
independent check agrees ([cross-check request](../TASK43_CROSS_CHECK_REQUEST.md)).

- **Protocol.** [PREREGISTRATION_TASK43_DRAFT.md](../PREREGISTRATION_TASK43_DRAFT.md), "Memory — M-PG", the IVFFlat
  known-answer decision and the B amendment (7 December 2026); B in [MPG_MEMORY_BASE_B_2026-12-07.md](MPG_MEMORY_BASE_B_2026-12-07.md).
- **Design.** End-of-W1 1M snapshot per arm (E1, DLI-best, HNSW, IVFFlat, CLI, C-CLI); knob = smallest grid point
  reaching 0.90 under C1 on the test panel at batch 20; budgets ceil_MiB(B + f·F), f = 1, ½, ¼; three passes per
  capped evaluation (cold after eviction, then two warm).

## 0. Jobs and gates
- Builds 26375533–38 and their gates; capped evaluations (18) once authorised: *pending*.

## 1. Builds: F, knob, budgets
*Pending agreement.*

## 2. Capped evaluations: recall, p50 and p95 (order statistic s[⌊p·n⌋]), major faults, read bytes, peak charge
*Pending agreement.* Faults are not bytes read; both are reported.

## 3. Answer consistency and cap enforcement
*Pending.*

## 4. Limits
- B is final (amendment of 8 December 2026): peak anonymous + peak shared memory measured at 1M (423,067,648 bytes).
  Qdrant's A10.2/A14.2 B is a process base measured at 100K and frozen with data, so "B" differs in definition between
  the engines; neither study is a cross-engine comparison.
- The cgroup is v1 with memory = memsw; page cache is charged. One snapshot per arm, one seed.
