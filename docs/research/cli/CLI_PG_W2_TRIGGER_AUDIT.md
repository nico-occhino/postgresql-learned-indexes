# W2 CLI versus CLI-I trigger and state audit

This is a descriptive replay-log comparison for Constant-R at seed
20261201. CLI job 26132133 and CLI-I job 26132134 are the accepted
W2 retries. Both batch logs match their independent validator receipt
and the archive checksum entry. The state comparison is independent
of the frozen work and recall calculations.

Neither drift policy fired in any of the 20 maintenance batches.
Neither arm fired growth or ran DEDRIFT. Each ran 20 ordinary
splits. These splits can change the model without a drift or
growth trigger. Both runs logged the same
model SHA-256, preparation digest, live-ID SHA-256, generation,
bucket ID list where logged, and bucket populations at every batch.
The separate trigger-mode configuration remains different by design.
On this plan the identical logged state is consistent with the
identical registered work and Recall@30 at 50K.

CLI compares the pre-maintenance insert entropy with its build
baseline of 1.4325426483 bits and a strict +0.3 bit threshold.
CLI-I logs entropy as a diagnostic and applies its 8× imbalance
criterion to the pre-maintenance census. The exact pre-maintenance
imbalance value is absent from these archives. The table shows
its logged decision and gives the separately logged post-maintenance
ratio for context. A post-maintenance ratio cannot substitute for
the trigger input. The exact value also cannot be reconstructed
from the archived bucket populations alone. A prior published
histogram lacks each new or deleted row's bucket, and the current
histogram comes after redistribution. The trace provides aggregate
reassignments and affected bucket IDs without the per-bucket flows
needed to invert that split. The model SHA-256 cannot recover the
model bytes. The logged false decision on every nonempty census
establishes only that the pre-maintenance ratio was below 8×.
Growth uses the pre-maintenance allocated count
and exceeds 4,000 strictly for these runs (10 × 400). Each arm's
full digests are retained in the derived JSON.

| Batch | CLI entropy Δ (bits) and fired | CLI-I imbalance fired | Post-maintenance max/mean | Growth fired (CLI / CLI-I) | DEDRIFT (CLI / CLI-I) | Allocated buckets after | Model SHA-256 prefix | Preparation digest prefix |
|---:|---|---|---:|---|---|---:|---|---|
| 0 | build | build | 4.63600 | build | build | 400 | `72629c63f53d` | `8e3f72f94ff7` |
| 1 | +0.000315 / no | no | 4.00840 | no / no | no / no | 440 | `9a6d93c8ba9a` | `60c6360e9650` |
| 2 | -0.157260 / no | no | 4.23000 | no / no | no / no | 450 | `49b1d1a911cd` | `6017e7ab88ca` |
| 3 | -0.240968 / no | no | 2.79220 | no / no | no / no | 460 | `abd03045096e` | `3f68f1647ce1` |
| 4 | -0.276011 / no | no | 2.91408 | no / no | no / no | 467 | `7d402c9e22f4` | `993f9be4ef29` |
| 5 | -0.308768 / no | no | 3.70194 | no / no | no / no | 474 | `c510ec0c27f1` | `a5e0ed6eb00c` |
| 6 | -0.342605 / no | no | 4.03172 | no / no | no / no | 484 | `9634517f6e32` | `255521b1ab87` |
| 7 | -0.365428 / no | no | 3.34747 | no / no | no / no | 493 | `1371ac7b4fa9` | `29b84881abd3` |
| 8 | -0.372225 / no | no | 4.18335 | no / no | no / no | 501 | `f62da9e908dc` | `22582cc2ea58` |
| 9 | -0.388508 / no | no | 4.68076 | no / no | no / no | 511 | `67c4ae7e19b5` | `f67d0d05a325` |
| 10 | -0.397288 / no | no | 4.48240 | no / no | no / no | 520 | `3d23b5ff5068` | `9f843c0cd4c5` |
| 11 | -0.409405 / no | no | 4.39370 | no / no | no / no | 530 | `37fee6c51c5c` | `7b64e5750909` |
| 12 | -0.443823 / no | no | 5.69024 | no / no | no / no | 544 | `38cf2c247cad` | `2e52ee3710de` |
| 13 | -0.441071 / no | no | 3.94760 | no / no | no / no | 556 | `844d34ca0e88` | `7f90305c5283` |
| 14 | -0.451618 / no | no | 3.04535 | no / no | no / no | 565 | `1309ee09c47e` | `b2457b70c940` |
| 15 | -0.480146 / no | no | 4.17144 | no / no | no / no | 573 | `95421ccaaa79` | `1a5a832501f1` |
| 16 | -0.495873 / no | no | 4.87134 | no / no | no / no | 582 | `f1c456703072` | `03decb52c3da` |
| 17 | -0.520229 / no | no | 4.87575 | no / no | no / no | 591 | `79bdcbe50932` | `b4e4200e8522` |
| 18 | -0.526035 / no | no | 5.33416 | no / no | no / no | 598 | `90f92cc65f59` | `063cc9e9477e` |
| 19 | -0.536755 / no | no | 5.06616 | no / no | no / no | 606 | `3d47068e1206` | `656db19c7276` |
| 20 | -0.540929 / no | no | 5.43660 | no / no | no / no | 615 | `6d31e3534466` | `851a8ceb8e82` |

[Derived W2 receipt](../CLI_PG_W2_TRIGGER_AUDIT.json), SHA-256 `c4f6f0645f8df51d9eeec78e5487f71975ffc145db51e84179f5663037a49965`.
