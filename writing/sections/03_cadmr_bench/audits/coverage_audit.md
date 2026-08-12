# Distributional Coverage Audit

## Coverage Summary

- Categories: six categories with ten cases each.
- Subtypes: 26 total; `return_after_interruption` and `multi_memory_constraints` each occur 10 times, while other subtypes occur one or two times.
- Domains: 15 labels; counts range from 1 to 9. Travel logistics is highest at 9; presentation review at 7; workshop outline at 6.
- Memories per case: 40 cases have two, 20 have three.
- Active constraints: 30 cases have none, 30 have one; all constraints are `high`, `hard`, and `current`.
- Usage states: USABLE 70, CONSTRAINED 29, STALE 11, NOISE 30, SUSPENDED 0.
- Usage combinations: 19 CONSTRAINED+USABLE; 10 CONSTRAINED+USABLE+USABLE; 10 NOISE+NOISE+USABLE; 10 NOISE+USABLE; 11 STALE+USABLE.
- History: 20 cases have four sessions/eight turns; 30 have five sessions/ten turns; 10 have six sessions/twelve turns.
- Probe length: 6–17 normalized words, median 11.
- Rubrics: every case has exactly three required and two forbidden items. Required items contain 4–11 words (median 6); forbidden items 5–11 (median 7).
- Skeletons: 36 used; 24 appear twice and 12 once; maximum reuse two.
- Subjects: 68 distinct strings across 140 memory mentions.

## Full Distributions

### Subtypes

| Subtype | Count |
|---|---|
| access_window_replaced | 1 |
| ambiguous_document | 2 |
| ambiguous_file | 2 |
| ambiguous_message | 1 |
| ambiguous_people | 2 |
| ambiguous_thread | 2 |
| ambiguous_update | 1 |
| audience_changed | 2 |
| audience_constraint | 2 |
| capacity_constraint | 1 |
| channel_changed | 2 |
| channel_constraint | 2 |
| deadline_replaced | 2 |
| departure_replaced | 2 |
| environment_constraint | 1 |
| format_changed | 1 |
| meeting_time_replaced | 1 |
| mobility_constraint | 2 |
| multi_memory_constraints | 10 |
| outline_replaced | 2 |
| priority_changed | 1 |
| privacy_constraint | 2 |
| purpose_changed | 2 |
| return_after_interruption | 10 |
| scope_changed | 2 |
| venue_room_changed | 2 |

### Domains

| Domain | Count |
|---|---|
| client communication | 2 |
| client update | 5 |
| document planning | 2 |
| document privacy | 5 |
| event scheduling | 5 |
| landlord repair email | 5 |
| presentation planning | 1 |
| presentation review | 7 |
| research planning | 3 |
| study scheduling | 5 |
| teaching plan | 2 |
| travel logistics | 9 |
| work communication | 2 |
| work scheduling | 1 |
| workshop outline | 6 |

## Interpretation Boundary

Category balance does not imply semantic diversity or real-world representativeness. `topic_reentry` and `compositional_memory` each use one subtype, all active constraints share the same priority/strength/time descriptors, subtype counts are uneven, and SUSPENDED has zero support.
