# A13-PG: code changes and 10M trial

**Dated note, written before any trial job. 17 December 2026.** The author approved the code, the tests and the 10M trials on
17 December. **No 100M job may be submitted before the author approves a 100M protocol.** This trial is not a thesis result.

## Purpose
Show that each arm can be built, stopped, saved, restored and continued on the cluster, and measure time, memory and disk, so that
the 100M protocol can use measured costs. The trial gives no recall or speed claim and selects no grid or threshold.

## Design
- Data: the first 10,000,000 rows of `corpus-100m.f16` (the live set of batch 0 in the plan `W1-100M`), IDs 1 to 10,000,000.
- Two steps: 9,500,000 rows, then 500,000 rows. The split exists only to test stop, save, restore and continue. The 100M study
  keeps the batches of the plan (10M, then 20 × 4.5M).
- Queries: the first 50 **validation** queries of `W1-100M`. No test query is opened.
- Arms, grids and settings: `rehearsal.json`. Buffer 10,000 and arity 10 (E1, DLI-best), bucket maximum 10,240 (CLI, C-CLI),
  10,000 lists (IVF/5, rebuilt before each evaluation), HNSW with pgvector's defaults.
- One job per arm: 8 CPUs, 96 GB, 250 GB local SSD, 12 h, standard excluded clusters. If an arm does not fit, it is reported;
  only a confirmed walltime cut may be replaced.
- The saved data directory on brno2 is the job's own transient copy. The job deletes it after the restored copy has the same
  SHA-256 and the second window has finished. If the job fails, the copy stays.

## Differences from the released studies
1. Buffer size is a compile option (default 5,000; the released builds keep their value).
2. Page reuse is on for E1 and DLI-best. The released runs had it off. The earlier paired check found the same answers and work.
3. HNSW, IVF, CLI and C-CLI rows are inserted by 8 connections. The 1M studies used one. This changes the HNSW graph order.
4. Server settings: `shared_buffers` 16 GB, `max_wal_size` 32 GB.
5. CLI and C-CLI inserts and scans keep the decoded model in memory (`cli.cache_model`, default off). Their times are therefore
   not comparable with the released C-CLI latencies, which include loading the model. Answers and work are the same.
6. DLI-best reads the live count of a level from its directory instead of visiting all postings.
7. The model size limit is 64 MiB (was 16 MiB). CLI state is exported as a stream, and the trainer reads only the rows it uses.

## Gates
- Row IDs of the table equal the stream after every step; the index holds every live row (DLI census, CLI membership; IVF by full
  search). HNSW has no such census.
- For 5 queries the exact answers equal a full SQL scan. For 2 queries a full index search finds all rows and the exact top 30
  (E1, DLI-best, CLI, C-CLI: 30 of 30 within ties; IVF: at least 29, because pgvector ranks normalized, rounded copies).
- Saved and restored archives have the same SHA-256. After the restore, ten queries give the same answers and work as before the
  stop.
- Before the trials, one gate job runs `tests/a13_resume.py` with the cluster build for all six arms on 250,000 rows.

## Local checks before submission
- Stopped, copied and resumed runs equal uninterrupted ones in every row for E1, DLI-best, CLI and C-CLI (250,000 real rows).
  pgvector draws from an unseeded generator, so two IVF or HNSW builds always differ; for those arms the tables and the exact
  answers agree, and for HNSW also the ten queries before and after the stop. IVF had no index at the local stop, so its ten
  queries are first checked in the trial, which stops after an IVF build. My first version of this test demanded equal rows for IVF and failed at batch 0,
  before any stop; the criterion was corrected for that reason.
- Cached and uncached CLI and C-CLI searches agree in 96 comparisons each, also after a publication by another session and after
  a rollback. The streamed export equals the JSON export.
- 254 unit tests (14 skipped), 41 of 41 native tests, seven crash-injection suites. `run_recycle.sh` without options failed once:
  the server needed more than 60 s to recover while five other test databases were running. Alone it passed (15 of 15).
- DLI-best gives the same answers and work as the earlier build in 72 rows.
