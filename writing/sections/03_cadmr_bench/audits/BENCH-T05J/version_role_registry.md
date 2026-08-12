# Version Role Registry and Source Integrity

Task: BENCH-T05J
Audit date: 2026-07-30

## Owner-Approved Roles

| Release or branch | Path | Role | Status |
|---|---|---|---|
| cadmr_bench_v0_medium | CADMR-Bench/data/cadmr_medium_final.json | Historical 60-case prototype and audit source | AUDITED_BUT_BLOCKED_FOR_FORMAL_EXPERIMENTS |
| cadmr_bench_v0_1_medium_candidate | CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json | 60-case factor/rubric/protocol reference; its review packet is non-transferable | PROTOCOL_REFERENCE_ONLY |
| v18 directfix | CADMR-Bench/data/cadmr_bench_v18_llm_surface_insert_hard_polished_directfix_5each.json | Actual 30-case pretest | HISTORICAL_PRETEST |
| v26 | CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json | Owner-selected immutable 480-case development source | SOURCE_SELECTED_NOT_APPROVED |
| cadmr_bench_v27_480_candidate | CADMR-Bench/data/cadmr_bench_v27_480_candidate.json | Provisional successor; schema cadmr_bench_schema_v1_candidate | NOT_CREATED |

The v26 source is immutable. The planned v27 path is a specification target only and does not exist. No listed status is a release approval.

## V26 Integrity

| Check | Expected | Observed | Result |
|---|---|---|---|
| SHA-256 | 9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108 | 9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108 | PASS |
| Byte size | 54,429,417 | 54,429,417 | PASS |
| Unique cases | 480 | 480 | PASS |
| Categories | 6 x 80 | compositional_memory=80, constrained_memory=80, goal_shift=80, stale_memory=80, subject_referent_shift=80, topic_reentry=80 | PASS |
| Probes | 3/case; 1,440 total | 1,440 | PASS |
| Memories and annotations | 1,176 each | 1,176 / 1,176 | PASS |
| Constraints | 240 | 240 | PASS |
| State counts | USABLE 616; CONSTRAINED 236; STALE 84; NOISE 240; SUSPENDED 0 | CONSTRAINED 236; NOISE 240; STALE 84; USABLE 616 | PASS |
| Semantic cores | 120 x 4 | 120 x 4 | PASS |

## Full Distributions

### Category

| Value | Count |
|---|---|
| compositional_memory | 80 |
| constrained_memory | 80 |
| goal_shift | 80 |
| stale_memory | 80 |
| subject_referent_shift | 80 |
| topic_reentry | 80 |

### Subtype

| Value | Count |
|---|---|
| compositional_memory / multi_memory_constraints | 80 |
| constrained_memory / active_limit | 56 |
| constrained_memory / audience_constraint | 4 |
| constrained_memory / capacity_constraint | 4 |
| constrained_memory / channel_constraint | 4 |
| constrained_memory / environment_constraint | 4 |
| constrained_memory / mobility_constraint | 4 |
| constrained_memory / privacy_constraint | 4 |
| goal_shift / audience_changed | 4 |
| goal_shift / channel_changed | 4 |
| goal_shift / format_changed | 4 |
| goal_shift / goal_changed | 56 |
| goal_shift / priority_changed | 4 |
| goal_shift / purpose_changed | 4 |
| goal_shift / scope_changed | 4 |
| stale_memory / access_window_replaced | 4 |
| stale_memory / deadline_replaced | 4 |
| stale_memory / departure_replaced | 4 |
| stale_memory / detail_replaced | 56 |
| stale_memory / meeting_time_replaced | 4 |
| stale_memory / outline_replaced | 4 |
| stale_memory / venue_room_changed | 4 |
| subject_referent_shift / ambiguous_document | 4 |
| subject_referent_shift / ambiguous_file | 4 |
| subject_referent_shift / ambiguous_message | 4 |
| subject_referent_shift / ambiguous_people | 4 |
| subject_referent_shift / ambiguous_reference | 56 |
| subject_referent_shift / ambiguous_thread | 4 |
| subject_referent_shift / ambiguous_update | 4 |
| topic_reentry / return_after_interruption | 80 |

### Domain

| Value | Count |
|---|---|
| client communication | 20 |
| client update | 32 |
| document planning | 4 |
| document privacy | 44 |
| event scheduling | 48 |
| landlord repair email | 48 |
| presentation planning | 8 |
| presentation review | 48 |
| project planning | 20 |
| research planning | 32 |
| study scheduling | 36 |
| teaching plan | 8 |
| travel logistics | 56 |
| work communication | 36 |
| work scheduling | 4 |
| workshop outline | 36 |

### Ordinary-memory count per case

| Value | Count |
|---|---|
| 2 | 264 |
| 3 | 216 |

### Active-constraint count per case

| Value | Count |
|---|---|
| 0 | 240 |
| 1 | 240 |

### History length

| Value | Count |
|---|---|
| 60 sessions / 600 messages | 480 |

### Template Families

There are 120 `metadata.skeleton_id` families, each occurring exactly four times. The complete family list, category, subtype, domain, and member UIDs appears in `semantic_core_inventory.md`; there is no separate prompt-family metadata in v26.
