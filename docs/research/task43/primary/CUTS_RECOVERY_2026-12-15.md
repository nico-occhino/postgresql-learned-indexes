# Six walltime cuts, 15 December 2026

PBS reports exit −29 for the six windows below. The author authorized splitting confirmed cuts on 15 December. The
[v5 plan](windows-v5.json) replaces them with 22 single-batch windows. Batches, queries, grids, panels, gates, runtime
26336463 and every other window are unchanged. Original archives stay as evidence and **none of their rows are used**,
including finished batches.

| Job | Window | Finished before the cut | Replacement |
|---|---|---|---|
| 26516130 | W3 ids 20261201 S-LMI, batches 16–19 | 16–18 | 4 × 16 h |
| 26516131 | W3 mq 20261201 S-LMI, batches 16–19 | 16–18 | 4 × 16 h |
| 26516133 | W3 ids 20261205 S-LMI, batches 16–19 | 16–18 | 4 × 16 h |
| 26516134 | W3 mq 20261205 S-LMI, batches 16–19 | 16–18 | 4 × 16 h |
| 26516135 | W3 ood 20261205 S-LMI, batches 16–19 | 16–18 | 4 × 16 h |
| 26516416 | A9 DreaMS W1 CLI, batches 18–19 | 18 | 2 × 14 h |

**Sizing, from run times only.** The slowest W3 job rebuilt batches 0–15 in 4.96 h and evaluated batch 18 in 3.72 h. Scaled
to batch 19 and rounded up this gives 6.2 h + 3.9 h = 10.1 h, used for all five because PBS may place any of them on a
slow node. Two batches would exceed the 12 h planning limit. DreaMS: 0.50 h and 7.38 h measured, planned as 0.7 h + 8.0 h.
Requests are 1.5 times the plan. Each window trains its own model from batch zero, as every window does.

26516374 (DreaMS W1 C-CLI, batches 10–11) was still running near its limit and is not part of this plan.
