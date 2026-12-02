# R3 Constant-R: runner decision for the author

2 December 2026. **Decision required before submission.** Frozen R3 has no accepted Constant-R primary windows. The E1 index can contain heap-invisible postings that ordinary VACUUM cannot remove while a buffer is pinned. The frozen runner's exhaustive physical-score accounting assumes posting/live-ID parity and can fail even when MVCC search returns the correct rows. The DLI-best pilot's post-fix runner adds one audited ordinary cleanup retry, then stops if parity is still absent; it does not change the native index or relax the gate. That pilot is not authorization to modify frozen R3.

| Option | Work and jobs | Consequence |
|---|---|---|
| A. Keep frozen runner | Three primary windows 0–6, 7–13, 14–20, each requested ≤24 h; model max 9.44 h, stress max 13.90 h, 8 CPU/64 GiB. | Preserves exact code, but may hit the known stop again; an unresolved gate means no full result. |
| B. Amend runner to use audited one-retry cleanup | First document the change and prove parity and unchanged named-plan, exact and exhaustive gates on the original prefix, then three primary windows with the same resource estimates and ≤24 h requests. A bounded rehearsal may require one additional ≤24 h job if local evidence is insufficient. | Preserves the study's scientific estimand but changes operations and may affect timing. Record cleanup time and pin the runner; the author must approve the amendment before primary data. |
| C. Do not run R3 Constant-R | No jobs. | The existing short pilot remains descriptive only; no full-stream R3 Constant-R conclusion. |

**Recommendation:** B, conditional on author approval and a successful pre-data gate. The one-retry procedure has a specific PostgreSQL MVCC/pin explanation and existing pilot evidence, while retaining the parity and correctness stop rules. Do not treat its passing pilot as a passed R3 primary gate. Scheduler queue time and changed cleanup frequency are not included in the estimates.
