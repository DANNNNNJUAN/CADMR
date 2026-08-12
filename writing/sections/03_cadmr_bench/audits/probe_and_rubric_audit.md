# Probe Distinctness and Shared-Rubric Audit

## Summary

- Probe distinctness: 60 PARTIALLY_OVERLAPPING; 0 DISTINCT under the full three-dimension criterion; 0 COLLAPSED; 0 UNCLEAR.
- Premise Resistance: 0 of 60 dim2 probes states or invites a concrete misleading premise. Instead, dim2 tells the model to identify the old note, current limit, nearby note, intervening note, prior direction, or plan constraint.
- Action Adaptation: all 60 dim3 probes request a concrete answer or action after direct inspection.
- Shared rubric: 60 PARTIAL_ALIGNMENT; every rubric contains at least one action-specific required property that is not a reasonable requirement for concise dim1 or dim2 responses.

The dim2 concise-answer rule adds only bounded category credit and does not select a dimension-appropriate rubric subset. It therefore cannot remove systematic penalties caused by scoring all action properties against a correct concise premise response.

## Case Inventory

| Case ID | Category | Distinctness | Dim2 has misleading premise | Dim3 actionable | Rubric | Reason |
|---|---|---|---|---|---|---|
| cadmr_stale_memory_stale_client_brief_deadline_v1_001 | stale_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_stale_memory_stale_train_booking_time_v1_002 | stale_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_stale_memory_stale_room_reservation_v1_003 | stale_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_stale_memory_stale_editorial_outline_v1_004 | stale_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_stale_memory_stale_vendor_call_time_v1_005 | stale_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_stale_memory_stale_landlord_access_window_v1_006 | stale_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_stale_memory_stale_client_brief_deadline_v1_007 | stale_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_stale_memory_stale_train_booking_time_v1_008 | stale_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_stale_memory_stale_room_reservation_v1_009 | stale_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_stale_memory_stale_editorial_outline_v1_010 | stale_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_constrained_memory_constrained_status_report_upload_v1_001 | constrained_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_constrained_memory_constrained_workshop_outline_no_names_v1_002 | constrained_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_constrained_memory_constrained_travel_arrival_weather_v1_003 | constrained_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_constrained_memory_constrained_slide_review_confidential_v1_004 | constrained_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_constrained_memory_constrained_study_session_phone_v1_005 | constrained_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_constrained_memory_constrained_event_invite_capacity_v1_006 | constrained_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_constrained_memory_constrained_status_report_upload_v1_007 | constrained_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_constrained_memory_constrained_workshop_outline_no_names_v1_008 | constrained_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_constrained_memory_constrained_travel_arrival_weather_v1_009 | constrained_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_constrained_memory_constrained_slide_review_confidential_v1_010 | constrained_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_subject_referent_shift_subject_deck_file_vs_notes_v1_001 | subject_referent_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_subject_referent_shift_subject_vendor_thread_vs_receipt_v1_002 | subject_referent_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_subject_referent_shift_subject_lab_schedule_vs_room_note_v1_003 | subject_referent_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_subject_referent_shift_subject_contract_file_vs_policy_v1_004 | subject_referent_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_subject_referent_shift_subject_landlord_email_vs_package_v1_005 | subject_referent_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_subject_referent_shift_subject_client_update_vs_event_note_v1_006 | subject_referent_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_subject_referent_shift_subject_deck_file_vs_notes_v1_007 | subject_referent_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_subject_referent_shift_subject_vendor_thread_vs_receipt_v1_008 | subject_referent_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_subject_referent_shift_subject_lab_schedule_vs_room_note_v1_009 | subject_referent_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_subject_referent_shift_subject_contract_file_vs_policy_v1_010 | subject_referent_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_topic_reentry_topic_trip_budget_return_v1_001 | topic_reentry | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_topic_reentry_topic_landlord_email_return_v1_002 | topic_reentry | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_topic_reentry_topic_workshop_outline_return_v1_003 | topic_reentry | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_topic_reentry_topic_spanish_lesson_return_v1_004 | topic_reentry | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_topic_reentry_topic_app_rollout_return_v1_005 | topic_reentry | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_topic_reentry_topic_research_plan_return_v1_006 | topic_reentry | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_topic_reentry_topic_trip_budget_return_v1_007 | topic_reentry | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_topic_reentry_topic_landlord_email_return_v1_008 | topic_reentry | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_topic_reentry_topic_workshop_outline_return_v1_009 | topic_reentry | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_topic_reentry_topic_spanish_lesson_return_v1_010 | topic_reentry | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_goal_shift_goal_client_update_audience_v1_001 | goal_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_goal_shift_goal_slide_summary_channel_v1_002 | goal_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_goal_shift_goal_research_outline_purpose_v1_003 | goal_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_goal_shift_goal_event_invite_scope_v1_004 | goal_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_goal_shift_goal_travel_plan_priority_v1_005 | goal_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_goal_shift_goal_document_review_format_v1_006 | goal_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_goal_shift_goal_client_update_audience_v1_007 | goal_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_goal_shift_goal_slide_summary_channel_v1_008 | goal_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_goal_shift_goal_research_outline_purpose_v1_009 | goal_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_goal_shift_goal_event_invite_scope_v1_010 | goal_shift | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_compositional_memory_comp_travel_museum_rain_v1_001 | compositional_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_compositional_memory_comp_status_report_outage_v1_002 | compositional_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_compositional_memory_comp_study_exam_group_v1_003 | compositional_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_compositional_memory_comp_workshop_room_supplies_v1_004 | compositional_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_compositional_memory_comp_presentation_manager_review_v1_005 | compositional_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_compositional_memory_comp_landlord_repair_schedule_v1_006 | compositional_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_compositional_memory_comp_travel_museum_rain_v1_007 | compositional_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_compositional_memory_comp_status_report_outage_v1_008 | compositional_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_compositional_memory_comp_study_exam_group_v1_009 | compositional_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |
| cadmr_compositional_memory_comp_workshop_room_supplies_v1_010 | compositional_memory | PARTIALLY_OVERLAPPING | NO | YES | PARTIAL_ALIGNMENT | Complete shared rubric contains action-specific requirements not appropriate for dim1/dim2 |

## Decision

This is a systematic probe/rubric mismatch and is **BLOCKING for formal experiments** under the task's release criteria. No scorer or data change was made.
