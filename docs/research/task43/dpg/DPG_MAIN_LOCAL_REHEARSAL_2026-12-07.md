# D-PG main: local end-to-end rehearsal of query-range parts — 7 December 2026

Requested by the Qdrant session before the first main part ran. Local only; no job and no real data.

**Setup.** Sealed runtime 26336463 (`runtime.tar.gz` SHA-256 `48b51ab1…`, identical to the stage `dpg-main-d221716`),
two PostgreSQL 18.6 servers on 127.0.0.1 (TCP, SCRAM, role task43), S = 2. Source `d221716` (the staged main mode).
Synthetic plan `make_dpg_main_fixture.py`: 8,000 rows, insert-only in 3 batches, 6 `test` queries, no payloads;
evaluated batches 1–2. Grids: DLI-best 1,000 and 10,000 (exhaustive); HNSW ef 40 and 200. Driver
`tools/dpg_main_local_rehearsal.sh`; check `tools/dpg_parts_join_check.py` (rows and oracle of parts 0-3 + 3-6
against the uninterrupted 0-6 run, timing fields and EXPLAIN timings excluded).

**Run r1.** All six runs (2 arms × {0-6, 0-3, 3-6}) completed with every gate passing; the plan audit ran on the
first query of each part (0 and 3).
- **DLI-best: the parts join exactly** into the uninterrupted run: 24/24 rows (ids, recall, every work count) and
  12/12 oracle records equal.
- **HNSW: oracle equal (12/12); rows differ in work counts** (24/24 rows, about 1%) and in one id list, recall equal.
  Two further uninterrupted 0-6 runs (repa, repb) differ from r1 and from each other by the same amount
  (r1 vs repa: 2 id lists, 24 work counts, 1 recall; repa vs repb: 1, 23, 1). Cause: pgvector assigns HNSW levels
  from an unseeded random generator, so every build is a different graph. **Not a defect of the parts**; no fix.

**Consequence for the main runs (for the author).** HNSW S = 2 and S = 4 are split into two parts, so their two query
halves are measured on two independent HNSW builds of the same stream; S = 1 (whole panel) uses one build. Each
query is still measured on a complete, valid build and the per-batch means pool both halves. Qdrant A10.3 ran HNSW
on the whole panel. This is disclosed with the D-PG results; no part was changed or resubmitted.
