# A12-PG and matched cleanup exchange, 13 December 2026

A12-PG and matched cleanup were frozen on 13 December in 5ed3331. This field
specification leaves estimators and admission rules unchanged. UTF-8 JSON, integer IDs unless noted, decimal string map keys for
batches, passes and knobs. Missing values use null, absent conditional keys as below.
Compare logical keys and exclusions exactly, numeric results at 1e-9 relative tolerance,
zero exactly. No pooling. Compare raw input hashes before exchange of derived outputs.

## Input manifests

One object per study. Required study (fpg, fpg-sens, dpg, dpg-rerun or mpg),
complete (true), not_admitted (array of rejection metadata, excluded). Require
SHA-256 of exact manifest bytes. Every admitted entry has arm, job (string), dir
($ROOT-relative), sha256sums_sha256 (lowercase hex digest of SHA256SUMS).
Verify archive checksums. Half-open lo:hi strings, queries also permits all.

* fpg and fpg-sens add coverage {cells,problems} and runs[]. Require no problems.
  Extra run keys workload,sets (string array),first,last (inclusive),queries,list,
  batches (admitted interval),completion. Consume run/W2 or run/W1 rows.jsonl.
  For matched cleanup also require config.json, runtime.jsonl and batches.jsonl
  under their respective archive root and workload directory. Match released
  W2 DLI-best jobs, partitions and hashes exactly. Only new controls in fpg-sens.
* dpg and dpg-rerun add runs[] with S,queries and, for rerun only, placement.
  Read arm/rows.jsonl and arm/batches.jsonl. Query-zero part owns timings.
* mpg adds builds[],base[],evals[] with kind build,base_full_memory,capped
  respectively. Base and evaluation add knob. Evaluations add f (number),
  budget_bytes,budget_mib. Use build arm files as above and eval/rows.jsonl.
  Base entries document provenance only. A12 uses the four released lists.
* Footprint supplement separate. Per arm use original snapshot job, archive
  SHA-256, F_bytes and main fork segment hashes. Report main_bytes,active_bytes
  (includes metapage),fallback_bytes,reachable_bytes (active plus fallback),
  reusable_bytes,pending_bytes,leaked_bytes,outside_bytes and each divided by F_bytes.
  No residency inference. No new capped run.

## A12-PG output

Top-level study,input_sha256 (map by source),concurrent_service (not performed),
unknown,caveats (text arrays),fpg,dpg,dpg-rerun,mpg-build,mpg-capped.
Summary = {n,mean,range:[min,max]} or {n:0}. Text descriptions need semantic agreement.

* fpg maps workload/arm/panel to cell. Each distributed source maps S to
  {dli_best:cell,hnsw:cell,proxy}. mpg-build maps arm to batch-20 cell with
  harness_inserts_per_s and composite_s by batch. mpg-capped maps arm/f to
  {knob,budget_bytes,passes} with pass 1–3 {recall,p50_ns,p95_ns,client_qps}.
* Cell = batches,service,at_50k,capped,target,unattained,excluded. Last two
  are batch arrays. at_50k and capped are separate summaries. target maps
  recall,raw_candidates,mean_ns,p50_ns,p95_ns to summaries. service is
  {qps,search_s} or null for incomplete attainment.
* batches maps batch to {excluded:"k=0"} or {at_50k,method,target,k}.
  method is exact, interpolated, capped or unreachable. target is null or
  {knob,recall,p50_ns,p95_ns,mean_ns,raw_candidates}. Unknown counters null.
* proxy = {label,series,S,arms,break_even_qf}. Label composite harness proxy,
  including ANALYZE and verification. Each arm has mean_composite_s and
  harness_inserts_per_s, plus client_p50_mean_s,harness_ac_s (ordered pairs
  of QF and seconds) when attained. Otherwise unavailable explains missing
  crossing or incomplete stream (omit rates if incomplete). break_even_qf is
  positive number, equal, X cheaper, Y cheaper or null. X is DLI-best.

## F-PG sensitivity output

study,seed,resamples,inputs_sha256,excluded_k0,per_arm,comparisons. The two
maps use workload/arm/panel. excluded_k0 lists affected batches. per_arm maps
batch to null or {W,upper,W_index,L_ns,rerank_mean,grid_point}. No crossing
means null W and latency. W is total scored work, upper flags first-grid bounds.
Exactly 20 rows keyed by family,family_size,X,Y,workload,set,metric. Each adds
R,decision,attained,eligible and, when attained, ci95,ci_bonferroni (endpoint pairs),
batches,resamples_rejected,upper_bound_x,upper_bound_y,per_batch (batch to {X,Y}).
Work adds index_only with the same statistics. No attainment gives null R.
All outer decisions descriptive. No confirmatory labels or changes to released files.

## Matched-cost output

descriptive (true),plan,query (digests),limitations,cells. Ten cells with
arm,panel,batches,missing,n,mean_s,range_s,summary. missing lists batch IDs.
For each paired batch report original_scheduled_s,matched_s,difference_s,
hardware (ordered pair of {job,cpu}, unknown if unavailable),original,matched.
Each side has k_eff and either excluded=true or W,median_ns,upper,attained,
knob,recall,fixed (knob to G1 recall). For positive k add fixed_recall_delta.
If both attain add delta {median_ns,recall,W}, omitting W if either upper.
Differences are matched minus original. Summary keys original_, matched_, delta_
plus W, median_ns, recall or fixed_<knob> use A12 summaries for available
values only. Omit empty keys and bounded work. No replay or inferred write time.

## 15 December — definition of service.search_s

The field was named but not defined, and the two sides filled it differently. Author decision: publish both, as
search_p50_mean_s (mean over batches of the median, the PostgreSQL value and the SC term of the proxy) and
search_mean_s (mean over batches of the mean, 1 / qps, the Qdrant value). Both are in seconds and belong to service.
Each side renames its key in all 84 cells (66 F-PG, 12 D-PG and rerun, 6 M-PG build) in a new file. Values do not
change and the original outputs stay as evidence. Renamed files: PostgreSQL A12-PG-renamed.json 606929aae0d97b86ba2c38a19f8328e1aa9d40f306f1338f96be7f7fada1f56a,
Qdrant A12_PG_independent_renamed.json b5b002daec1b71d13cb13fa17c3bebb15e9d0c82561d4ac1a9cb941fa9de3b31.
