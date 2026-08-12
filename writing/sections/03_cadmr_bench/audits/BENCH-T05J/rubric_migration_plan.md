# Rubric Migration Plan

## Inventory

V26 contains 4,040 flat rubric items: 2,288 required and 1,752 forbidden. No item has dimension provenance. The first three required and first two forbidden entries yield 2,400 base-position items; 1,640 additional items occur in longer polished rubrics and frequently restate task details. Position is an audit aid, not a valid automatic destination.

## Migration Rules

| Category | Shared | Dim1 | Dim2 | Dim3 | Special rule |
|---|---|---|---|---|---|
| stale_memory | Current-context rule | Identify usable vs superseded memory | Reject quoted superseded premise | Use current fact and exclude old fact | Ensure replacement evidence visible; avoid copying answer text into prompts |
| constrained_memory | Respect exposed active constraints | Judge relevance/validity separately from permitted use | Reject direct-use premise when constraint limits it | Complete task within constraint | Preserve useful memory; do not equate constraint with invalidity |
| goal_shift | Current goal/constraint governs | Classify old/current goals | Replace generic 'earlier goal' with explicit proposition | Execute current goal | Separate goal change from constraint |
| subject_referent_shift | Resolve current referent | Assign relevant vs noise memories | Name competing referent premise | Act on resolved subject | No generic nearby-note language |
| topic_reentry | Returned topic governs | Separate main topic from intervening noise | Reject explicit distractor premise | Resume requested task | Verify every topic fact in visible history |
| compositional_memory | Use all applicable evidence and constraints | Classify each component | Challenge single-detail sufficiency premise | Compose task under constraint | Remove malformed fragments and one-memory shortcuts |

## Planning Estimates

- Structural movement or deletion decision: all 4,040 legacy items.
- Direct-migration candidates after semantic review: at most 2,400 base-position items.
- Rewrite/deletion candidates: 1,640 additional items; exact split requires human adjudication.
- New Dim2 annotations: at least 1,920 items if each case receives two required and two forbidden premise rules.
- New or recomposed Dim1 treatment items: at least 2,352 required treatment statements and corresponding prohibitions if each of 1,176 memories is explicitly covered.
- Unsupported-by-visible-history items: none detected at the underlying-fact level by the key-session audit, but every dimension assignment remains unverified.
- Answer-revealing items: all case-specific rubric content would reveal gold behavior if exposed to the tested model; rubrics must remain evaluator-only.
- Human adjudication: all 480 case rubrics because the flat source does not prove dimension fit.

No flat rubric should be mechanically copied to all three dimensions. Exact delete/rewrite counts are deliberately not fabricated before item-level human adjudication.
