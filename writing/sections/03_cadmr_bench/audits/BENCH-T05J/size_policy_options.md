# Successor Size Policy Options

The audit establishes that keeping all 480 source rows unchanged would preserve 360 non-substantive repetitions. Case-count preservation is therefore not a sufficient quality rationale.

| Option | Retained existing cases | Rubric migration only | Probe rewrite | Factor annotation | History repair/build | Replacement/omission | Human-review burden | Implementation risk | Split implications |
|---|---|---|---|---|---|---|---|---|---|
| A: 480 by meaningful four-way redesign | 120 | 120 | 40 retained + 360 redesigned | All ~1,176 | 360 histories rebuilt; 120 audited | 360 | Dual/targeted review of 480 and ~1,176 annotations | Very high | 160/160/160 possible; groups isolated |
| B: 144 focused candidate (recommended) | 120 representatives + 24 rebuilt counterparts | 120 retained cases; 24 authored under successor schema | 40 retained partial-premise cases + 24 new | All retained/new, estimated ~353 annotations | 24 new histories; retained histories need semantic confirmation, not automated repair | 24 rebuilt variants; 336 source repetitions omitted | 144 case reviews; ~353 factor reviews; risk-focused second pass | Moderate | 48/48/48 with 8 cases/category/split |
| C: 480 by new cores | 120 | 120 | 40 retained + all new cases | All ~1,176+ | 360 new histories | 360 redundant variants replaced by new semantic cores | Full review of 480 new/retained cases | Very high | 160/160/160; more domains/subtypes but complex balancing |

## Recommendation

Recommend Option B: a 144-case candidate comprising one representative from every one of the 120 semantic cores plus 24 explicitly redesigned counterfactual counterparts. The 24 counterparts should carry genuine decisive changes and provide the proposed SUSPENDED coverage. This preserves all observed semantic cores, removes 336 unsupported repetitions, and adds a controlled axis rather than treating surface rewriting as diversity. The exact size remains a human-controlled release decision.
