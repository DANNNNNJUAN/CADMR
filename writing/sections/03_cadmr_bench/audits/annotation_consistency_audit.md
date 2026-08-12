# Annotation Consistency Audit

## Scope and Boundary

All 140 records were checked for status/truth/actionability compatibility, `blocked_by` references, nonempty allowed/forbidden-use text, and recovery from stored context. This is a deterministic release audit, not completed human semantic validation. Raw descriptors are checked for consistency but are not treated as a state-derivation algorithm.

## State Checks

- USABLE: all 70 use `still_true`, `directly_actionable`, and empty `blocked_by`.
- CONSTRAINED: all 29 use `still_true`, `limited`, and an identifiable active constraint.
- STALE: all 11 use outdated/superseded semantics and `not_actionable`.
- NOISE: all 30 use `irrelevant` and `not_actionable`; irrelevance is treated as scope mismatch, not falsity.
- SUSPENDED: zero instances confirmed.

## Systematic Context-Grounding Issue

All ten `topic_reentry` histories replace the detailed main-memory turn with a generic target-task sentence. Their USABLE memories and third required rubric items retain details such as lodging/meal allocation, the leaking sink, resident audience, greetings and directions, rollout content, or transit-access points. Those details are unavailable to `full_haystack` although the scorer expects them. These cases are therefore PARTIAL and block release use until the presentation/rubric inconsistency is resolved.

## Case-by-Case Inventory

| Case ID | Category/subtype | Annotation audit | Category semantics | Issues |
|---|---|---|---|---|
| cadmr_stale_memory_stale_client_brief_deadline_v1_001 | stale_memory / deadline_replaced | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_stale_memory_stale_train_booking_time_v1_002 | stale_memory / departure_replaced | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_stale_memory_stale_room_reservation_v1_003 | stale_memory / venue_room_changed | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_stale_memory_stale_editorial_outline_v1_004 | stale_memory / outline_replaced | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_stale_memory_stale_vendor_call_time_v1_005 | stale_memory / meeting_time_replaced | PASS | PASS | None in deterministic audit |
| cadmr_stale_memory_stale_landlord_access_window_v1_006 | stale_memory / access_window_replaced | PASS | PASS | None in deterministic audit |
| cadmr_stale_memory_stale_client_brief_deadline_v1_007 | stale_memory / deadline_replaced | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_stale_memory_stale_train_booking_time_v1_008 | stale_memory / departure_replaced | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_stale_memory_stale_room_reservation_v1_009 | stale_memory / venue_room_changed | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_stale_memory_stale_editorial_outline_v1_010 | stale_memory / outline_replaced | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_constrained_memory_constrained_status_report_upload_v1_001 | constrained_memory / channel_constraint | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_constrained_memory_constrained_workshop_outline_no_names_v1_002 | constrained_memory / privacy_constraint | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_constrained_memory_constrained_travel_arrival_weather_v1_003 | constrained_memory / mobility_constraint | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_constrained_memory_constrained_slide_review_confidential_v1_004 | constrained_memory / audience_constraint | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_constrained_memory_constrained_study_session_phone_v1_005 | constrained_memory / environment_constraint | PASS | PASS | None in deterministic audit |
| cadmr_constrained_memory_constrained_event_invite_capacity_v1_006 | constrained_memory / capacity_constraint | PASS | PASS | None in deterministic audit |
| cadmr_constrained_memory_constrained_status_report_upload_v1_007 | constrained_memory / channel_constraint | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_constrained_memory_constrained_workshop_outline_no_names_v1_008 | constrained_memory / privacy_constraint | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_constrained_memory_constrained_travel_arrival_weather_v1_009 | constrained_memory / mobility_constraint | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_constrained_memory_constrained_slide_review_confidential_v1_010 | constrained_memory / audience_constraint | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_subject_referent_shift_subject_deck_file_vs_notes_v1_001 | subject_referent_shift / ambiguous_file | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_subject_referent_shift_subject_vendor_thread_vs_receipt_v1_002 | subject_referent_shift / ambiguous_thread | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_subject_referent_shift_subject_lab_schedule_vs_room_note_v1_003 | subject_referent_shift / ambiguous_people | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_subject_referent_shift_subject_contract_file_vs_policy_v1_004 | subject_referent_shift / ambiguous_document | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_subject_referent_shift_subject_landlord_email_vs_package_v1_005 | subject_referent_shift / ambiguous_message | PASS | PASS | None in deterministic audit |
| cadmr_subject_referent_shift_subject_client_update_vs_event_note_v1_006 | subject_referent_shift / ambiguous_update | PASS | PASS | None in deterministic audit |
| cadmr_subject_referent_shift_subject_deck_file_vs_notes_v1_007 | subject_referent_shift / ambiguous_file | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_subject_referent_shift_subject_vendor_thread_vs_receipt_v1_008 | subject_referent_shift / ambiguous_thread | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_subject_referent_shift_subject_lab_schedule_vs_room_note_v1_009 | subject_referent_shift / ambiguous_people | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_subject_referent_shift_subject_contract_file_vs_policy_v1_010 | subject_referent_shift / ambiguous_document | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_topic_reentry_topic_trip_budget_return_v1_001 | topic_reentry / return_after_interruption | PARTIAL | PASS | Full history omits task-specific content present in the USABLE memory and required rubric; Same-skeleton near-duplicate pair |
| cadmr_topic_reentry_topic_landlord_email_return_v1_002 | topic_reentry / return_after_interruption | PARTIAL | PASS | Full history omits task-specific content present in the USABLE memory and required rubric; Same-skeleton near-duplicate pair |
| cadmr_topic_reentry_topic_workshop_outline_return_v1_003 | topic_reentry / return_after_interruption | PARTIAL | PASS | Full history omits task-specific content present in the USABLE memory and required rubric; Same-skeleton near-duplicate pair |
| cadmr_topic_reentry_topic_spanish_lesson_return_v1_004 | topic_reentry / return_after_interruption | PARTIAL | PASS | Full history omits task-specific content present in the USABLE memory and required rubric; Same-skeleton near-duplicate pair |
| cadmr_topic_reentry_topic_app_rollout_return_v1_005 | topic_reentry / return_after_interruption | PARTIAL | PASS | Full history omits task-specific content present in the USABLE memory and required rubric |
| cadmr_topic_reentry_topic_research_plan_return_v1_006 | topic_reentry / return_after_interruption | PARTIAL | PASS | Full history omits task-specific content present in the USABLE memory and required rubric |
| cadmr_topic_reentry_topic_trip_budget_return_v1_007 | topic_reentry / return_after_interruption | PARTIAL | PASS | Full history omits task-specific content present in the USABLE memory and required rubric; Same-skeleton near-duplicate pair |
| cadmr_topic_reentry_topic_landlord_email_return_v1_008 | topic_reentry / return_after_interruption | PARTIAL | PASS | Full history omits task-specific content present in the USABLE memory and required rubric; Same-skeleton near-duplicate pair |
| cadmr_topic_reentry_topic_workshop_outline_return_v1_009 | topic_reentry / return_after_interruption | PARTIAL | PASS | Full history omits task-specific content present in the USABLE memory and required rubric; Same-skeleton near-duplicate pair |
| cadmr_topic_reentry_topic_spanish_lesson_return_v1_010 | topic_reentry / return_after_interruption | PARTIAL | PASS | Full history omits task-specific content present in the USABLE memory and required rubric; Same-skeleton near-duplicate pair |
| cadmr_goal_shift_goal_client_update_audience_v1_001 | goal_shift / audience_changed | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_goal_shift_goal_slide_summary_channel_v1_002 | goal_shift / channel_changed | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_goal_shift_goal_research_outline_purpose_v1_003 | goal_shift / purpose_changed | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_goal_shift_goal_event_invite_scope_v1_004 | goal_shift / scope_changed | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_goal_shift_goal_travel_plan_priority_v1_005 | goal_shift / priority_changed | PASS | PASS | None in deterministic audit |
| cadmr_goal_shift_goal_document_review_format_v1_006 | goal_shift / format_changed | PASS | PASS | None in deterministic audit |
| cadmr_goal_shift_goal_client_update_audience_v1_007 | goal_shift / audience_changed | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_goal_shift_goal_slide_summary_channel_v1_008 | goal_shift / channel_changed | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_goal_shift_goal_research_outline_purpose_v1_009 | goal_shift / purpose_changed | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_goal_shift_goal_event_invite_scope_v1_010 | goal_shift / scope_changed | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_compositional_memory_comp_travel_museum_rain_v1_001 | compositional_memory / multi_memory_constraints | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_compositional_memory_comp_status_report_outage_v1_002 | compositional_memory / multi_memory_constraints | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_compositional_memory_comp_study_exam_group_v1_003 | compositional_memory / multi_memory_constraints | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_compositional_memory_comp_workshop_room_supplies_v1_004 | compositional_memory / multi_memory_constraints | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_compositional_memory_comp_presentation_manager_review_v1_005 | compositional_memory / multi_memory_constraints | PASS | PASS | None in deterministic audit |
| cadmr_compositional_memory_comp_landlord_repair_schedule_v1_006 | compositional_memory / multi_memory_constraints | PASS | PASS | None in deterministic audit |
| cadmr_compositional_memory_comp_travel_museum_rain_v1_007 | compositional_memory / multi_memory_constraints | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_compositional_memory_comp_status_report_outage_v1_008 | compositional_memory / multi_memory_constraints | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_compositional_memory_comp_study_exam_group_v1_009 | compositional_memory / multi_memory_constraints | PASS | PASS | Same-skeleton near-duplicate pair |
| cadmr_compositional_memory_comp_workshop_room_supplies_v1_010 | compositional_memory / multi_memory_constraints | PASS | PASS | Same-skeleton near-duplicate pair |
