# Split Design

| Option | Case counts for 144-case recommendation | Balancing | Isolation | Use |
|---|---|---|---|---|
| 1: Development / Validation / Hidden Test (recommended) | 48 / 48 / 48 | 8 cases per category in each split; subtype/domain/prompt-family balance within feasible integer bounds | Core, skeleton family, and counterfactual group assigned atomically | Development supports tooling; validation supports selection; hidden test reserved for final reporting |
| 2: Public Development / Public Test / Hidden Challenge | 48 / 48 / 48 | 8 cases per category in each; challenge emphasizes long-history, SUSPENDED, composition, and referent risks without losing category balance | Same atomic grouping; challenge families unavailable in public splits where possible | Better public accessibility but public-test iteration raises overfitting risk |

## Recommendation

Use Option 1. Compute a normalized semantic-core hash before assignment; assign core/skeleton/counterfactual groups atomically; then optimize category, subtype, domain, prompt-family, state, and history-difficulty balance. No group may cross splits. If a 480-case option is later chosen, use 160/160/160 with the same constraints rather than row-level random splitting.
