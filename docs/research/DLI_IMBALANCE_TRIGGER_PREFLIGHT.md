# Imbalance trigger implementation and preflight

26 November 2026 · Protocol recorded before fresh query outcomes at commit `7dedbad`

The quality replay runs E1, E1R and the trigger through the same serial
ingestion and publication path. It uses the existing benchmark capture
for the two held-out MQ panels. The independent validator rebuilds live
ID sets, reconciles actual plans and trace IDs, checks known answers and
publication alignment, and summarizes recall, work and training cost.
Native code and the staged R3 release remain unmodified.

Two separate local checks passed:

- Native decision fixture. All 33 predictions matched the actual
  publication. On an occupied level 2, reuse was chosen when the
  largest bucket was 1.35× the mean, and retraining when it reached
  50.37×. The exhaustive named DLI scan returned the same ordered top
  30 as exact SQL. An earlier 31-publication fixture stopped before
  the next occupied level-2 event. Extending the fixture exercised
  the intended branch without adjusting the policy.
- Disjoint CLIP smoke. A separate 60K source slice used 2 snapshots,
  4 MQ test and 32 validation queries per snapshot and the 17-setting
  grid. The independent validator accepted **3,672 measured rows**
  across the three arms. It verified all exact and exhaustive gates
  and matched the publication schedules. The trigger had no occupied
  level-2 retraining event in this smoke, which measures correctness of
  the runner and validator. It does not test the research hypothesis.

The evidence and machine-readable validation are in
`2026-11-26-pg-r3-followups` under Research-Results. Run the native
fixture as `python -m native.dli.tests.imbalance_trigger_smoke` with a
new output directory, and use the quality runner and validator below
after verifying the full independent input manifest and resource envelope.

```bash
python -m native.dli.experiments.run_shift_imbalance PLAN CORPUS INPUT.SHA256 NEW_REPLAY
python -m native.dli.experiments.validate_shift_imbalance PLAN NEW_REPLAY
```

[Preregistration](PREREGISTRATION_DLI_IMBALANCE_TRIGGER.md)

## Independent inputs verified

The 1M-vector slice and exact Float64 plan are ready. All 205 payload
hashes passed. The 20 snapshots end at 919,937 live rows. The 1,000 MQ
test and 32 MQ validation queries match ordered, distinct held-out
source IDs. None of the held-out IDs occur in the insert stream.
Input manifest SHA-256
90f117f8b95c4c6fe2266cc178ef8ec1284c57d091805bb7aec679d1ca1deabf.
The full input is in `/var/tmp/pg-dli-trigger-inputs.a6jPVe6D`. The compact
provenance copy is in `2026-11-26-pg-r3-followups/fresh-input-pins`
under Research-Results.

The first production-scale policy run needs a measured launch envelope.
The slowest completed two-arm MQ window took 14 h 29 min for five
snapshots. Scaling by three arms and adding 20% contingency gives
approximately 26.1 hours for a comparable window. That is a planning
proxy, not runtime evidence for the new stream. Use shorter
windows if this projection holds. Each window has to replay the
prefix with all three arms and preserve the complete 20-snapshot
estimand. The fresh inputs contain no candidate-policy results.
