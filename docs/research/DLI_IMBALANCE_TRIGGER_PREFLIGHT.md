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
