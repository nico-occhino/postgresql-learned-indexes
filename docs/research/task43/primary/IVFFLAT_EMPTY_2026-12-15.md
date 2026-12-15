# IVFFlat empty replies, 15 December 2026

**Author amendment after observing ten failures, before any IVFFlat rerun.**
This reverses the initial decision to leave those windows unavailable. It relaxes
both the empty-result check and the strictly positive work check. It is a
post-failure change to admission and must be disclosed with the affected comparisons.

## Scope and gate

Only the ten named unfiltered W4/W5 IVFFlat windows in the
[recovery table](RECOVERY_2026-12-15.md) qualify. The conditional W3 window
26516310 passed the original gate and stays unchanged. Use complete attempt 2
windows from the same prefix, batch and query ranges. Retain the failed attempts
as evidence and exclude all of their rows. No selective query replay.

On both warm-up and measured calls, allow an empty reply only with one named
IVFFlat scan trace reporting exactly zero candidate distance calls, both SQL
aggregates NULL or both arrays empty, zero executor scores and valid timing.
Reject mixed shapes, a missing or duplicate trace, nonzero work on an empty
reply, zero work with returned IDs and all other invalid replies. The exhaustive
10,000-probe gate still requires the exact full top 30 under the registered
IVFFlat measure. Other methods and protocols retain their original rules.

For an admitted measured empty, retain ids=[], k_eff=30, recall30_g1=0 hits,
all actual counters (zero), and measured timings. Include the query in every
ordinary denominator. No floor, exclusion, interpolation change or substitution.
The search grid, estimators, families, decisions and all other gates stay fixed.
Binaries remain build 26336463.

## Audit and reporting

In ivfflat/empty_replies.jsonl log raw aggregate arrays, trace messages, executor
count and timing with batch, query, budget and phase for empty or malformed replies.
In ivfflat/empty_counts.json report measured and warm-up counts separately for
each batch and probe setting, including zero cells. Admit counts only from complete,
verified archives. Sum disjoint query windows once. An original verified window
has zero empty replies by construction. A failed or pending window is missing,
never a zero. The diagnostic log is supplementary and supplies no query rows.
