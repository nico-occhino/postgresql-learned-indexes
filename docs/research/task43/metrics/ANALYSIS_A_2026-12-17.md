# AG News and Llama analysis: details fixed before any result was read

17 December 2026, 44 of 46 windows verified and two running. The [protocol](PROTOCOL_2026-12-16.md) (part A) sets the question,
the runs and the families. No recall, work or latency value of part A has been read. Known: gate outcomes, run times, and that
Llama W1 HNSW passed under the new tie width. Also known, as the protocol says, are the A9-PG results on the five cosine datasets,
the Qdrant results on these two datasets, and the released HNSW runs on AG News and Llama W2.

- **Estimator, row checks and rules:** those of `pg_primary_analysis.py`, unchanged. W at the first crossing of 0.90, latency as the
  server-time order statistic s[⌊n/2⌋] at that grid point, 10,000 paired resamples, seed 20261204 restarted per comparison, the upper-bound
  rule, and the 80% attainment rule.
- **Batches:** 1–20 in the estimator, batch 0 reported as the baseline.
- **Comparisons, 20:** per dataset and workload, DLI-best against E1 on work (A9-A, size 14, rule A), and against HNSW and S-LMI/4 on
  work and latency (A9-B, size 56, rule B).
- **Empty S-LMI/4 replies** count as recall 0 under the existing rule.
- **Llama W2** can be undecidable or descriptive. In Qdrant, DLI-best against E1 was undecidable there. That outcome is reported as it is.
- **The new HNSW runs are the only ones used here.** They are not pooled with the released ones, which used another tie width and build.
- **Live sets** must be identical between arms at every batch. One failed window makes the whole run void.
- **Latency** mixes AMD processor models, as in A9-PG.

**Second analyzer.** It should be written from this note, the protocol and the frozen A9 documents, without opening
`tools/pg_metrics_analysis.py` or its test. Agreement: 1e-9 relative, identical decisions.

## Inputs, fixed before the analysis ran (17 December 2026)

The last window (26570874) passed at 46 of 46. No result had been read when these hashes were committed.

| File in stage `pg-metrics-analysis-stage-6cd5431` | SHA-256 |
|---|---|
| `metrics-inputs.json` (46 windows) | `41b126382d0be319b4b12d0bcd08f60e22df16489dcc5ec87706450e86247013` |
| `windows.json` | `c419448322f43f46f89f537ba16427bc2dbaa527cd12138fb7dd0e70397a6b77` |
| `source.tar` | `5b519fbd79eac434dd78651e248c108a721309fa7192f67baa27b36b5c8524c5` |
| `inputs.sha256` | `e25fb1d64655b6d712bf4967dbe6388955e3d6a2fb78587407f8dd84af098a68` |

## Output hash, committed before the output was opened

Job 26587853, exit 0. `metrics.json`: `315eb575334298374a8a417c28f96ca446373c8790c34b51ccc27813df2ad53c`. The results stay unreleased until the second analyzer agrees.
