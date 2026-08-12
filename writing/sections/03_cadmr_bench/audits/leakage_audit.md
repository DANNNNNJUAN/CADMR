# Leakage Audit

## Presentation Conditions

| Condition | Label rows | Memory-ID rows | Constraint-ID rows | Rubric-overlap rows | Cases with category-template cues | Interpretation |
|---|---|---|---|---|---|---|
| query_only | 0 | 0 | 0 | 0 | 60 | No direct field leakage |
| full_haystack | 0 | 0 | 0 | 6 | 60 | No direct field leakage |
| gold_memory_oracle | 0 | 0 | 0 | 6 | 60 | No direct field leakage |
| gold_behavior_oracle | 0 | 0 | 0 | 180 | 60 | Expected |

## Findings

- No standard prompt directly exposes category/subtype names, five usage labels, memory IDs, constraint IDs, `blocked_by`, allowed/forbidden-use fields, skeleton IDs, or construction instructions.
- The six rubric-overlap rows in `full_haystack` are the two duplicated client-audience goal-shift cases across three probes. The overlap is the natural-language constraint “avoid internal staffing details,” not serialization of a gold field. It is not classified as accidental direct leakage.
- `gold_memory_oracle` intentionally exposes gold-selected USABLE/CONSTRAINED memory content and active constraints, without treatment labels.
- `gold_behavior_oracle` intentionally exposes all required and forbidden properties and must be labeled an annotation-exposing upper-bound condition.
- Every case contains category-specific probe templates. These indirect cues disclose the expected reasoning pattern: stopping reliance on an earlier note, naming a current limit, ignoring a nearby note, excluding intervening notes, relegating an earlier direction to background, or combining details. This is not direct gold-field leakage, but it threatens construct validity and rule-score independence.

## Scoring Consequence

The rule scorer includes category-specific cue bonuses that overlap with these templates. A model can infer the category-level response form from the probe surface, so rule-score validity requires revision or a controlled cue-ablation audit before formal experiments.
