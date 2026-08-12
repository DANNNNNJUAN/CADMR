# Exact Duplicate and Similarity Audit

## Deterministic Normalization

Unicode NFKC normalization, case folding, whitespace/punctuation normalization, and identifier removal were applied. Complete-case comparison additionally mapped per-case memory and constraint IDs to positional placeholders and excluded release metadata.

## Exact Duplicates

| Surface | Total | Duplicate groups | Items in groups | Unique normalized values |
|---|---|---|---|---|
| complete_semantic_cases | 60 | 0 | 0 | 60 |
| histories | 60 | 0 | 0 | 60 |
| probe_sets | 60 | 22 | 44 | 38 |
| individual_probes | 180 | 53 | 156 | 77 |
| memories | 140 | 56 | 112 | 84 |
| constraints | 30 | 12 | 24 | 18 |
| required_items | 180 | 72 | 144 | 108 |
| forbidden_items | 120 | 48 | 97 | 71 |
| final_user_queries | 60 | 11 | 56 | 15 |

No complete semantic case or complete history is byte-equivalent after semantic projection. However, 22 exact probe-set pairs cover 44 cases, only 77 distinct normalized probe strings exist among 180 probes, and only 15 distinct final-user-query strings exist among 60 cases.

## Similarity Distributions Across 1,770 Case Pairs

| Metric | Min | Median | P90 | P95 | P99 | Max |
|---|---|---|---|---|---|---|
| jaccard | 0.1625 | 0.28304050000000003 | 0.425806 | 0.488722 | 0.907895 | 1.0 |
| char3_cosine | 0.321121 | 0.4884125 | 0.587331 | 0.62595 | 0.989028 | 0.999714 |
| tfidf_cosine | 0.054666 | 0.1144525 | 0.208425 | 0.266041 | 0.990394 | 1.0 |
| mean | 0.208191 | 0.295458 | 0.396832 | 0.447968 | 0.963418 | 0.999905 |

## Threshold Sensitivity for Mean of Three Views

| Threshold | Pairs | Same skeleton | Different skeleton | Within category | Cross category |
|---|---|---|---|---|---|
| 0.7 | 24 | 24 | 0 | 24 | 0 |
| 0.8 | 24 | 24 | 0 | 24 | 0 |
| 0.9 | 24 | 24 | 0 | 24 | 0 |
| 0.95 | 22 | 22 | 0 | 22 | 0 |
| 0.99 | 5 | 5 | 0 | 5 | 0 |

## All Pairs With Mean Similarity >= 0.90

| Left | Right | Token Jaccard | Char-trigram cosine | TF-IDF cosine | Mean |
|---|---|---|---|---|---|
| cadmr_subject_referent_shift_subject_vendor_thread_vs_receipt_v1_002 | cadmr_subject_referent_shift_subject_vendor_thread_vs_receipt_v1_008 | 1.0 | 0.999714 | 1.0 | 0.999905 |
| cadmr_topic_reentry_topic_landlord_email_return_v1_002 | cadmr_topic_reentry_topic_landlord_email_return_v1_008 | 1.0 | 0.995639 | 0.998596 | 0.998078 |
| cadmr_constrained_memory_constrained_slide_review_confidential_v1_004 | cadmr_constrained_memory_constrained_slide_review_confidential_v1_010 | 0.988889 | 0.997066 | 0.998858 | 0.994938 |
| cadmr_subject_referent_shift_subject_deck_file_vs_notes_v1_001 | cadmr_subject_referent_shift_subject_deck_file_vs_notes_v1_007 | 0.987342 | 0.996575 | 0.998985 | 0.994301 |
| cadmr_constrained_memory_constrained_travel_arrival_weather_v1_003 | cadmr_constrained_memory_constrained_travel_arrival_weather_v1_009 | 0.990099 | 0.994262 | 0.997392 | 0.993918 |
| cadmr_compositional_memory_comp_workshop_room_supplies_v1_004 | cadmr_compositional_memory_comp_workshop_room_supplies_v1_010 | 0.972477 | 0.995852 | 0.998119 | 0.988816 |
| cadmr_constrained_memory_constrained_workshop_outline_no_names_v1_002 | cadmr_constrained_memory_constrained_workshop_outline_no_names_v1_008 | 0.978947 | 0.992314 | 0.995099 | 0.988787 |
| cadmr_compositional_memory_comp_status_report_outage_v1_002 | cadmr_compositional_memory_comp_status_report_outage_v1_008 | 0.973214 | 0.99451 | 0.997208 | 0.988311 |
| cadmr_constrained_memory_constrained_status_report_upload_v1_001 | cadmr_constrained_memory_constrained_status_report_upload_v1_007 | 0.971429 | 0.99516 | 0.996418 | 0.987669 |
| cadmr_topic_reentry_topic_workshop_outline_return_v1_003 | cadmr_topic_reentry_topic_workshop_outline_return_v1_009 | 0.969388 | 0.994635 | 0.994962 | 0.986328 |
| cadmr_goal_shift_goal_research_outline_purpose_v1_003 | cadmr_goal_shift_goal_research_outline_purpose_v1_009 | 0.967033 | 0.99321 | 0.995513 | 0.985252 |
| cadmr_compositional_memory_comp_travel_museum_rain_v1_001 | cadmr_compositional_memory_comp_travel_museum_rain_v1_007 | 0.964602 | 0.994447 | 0.996605 | 0.985218 |
| cadmr_topic_reentry_topic_trip_budget_return_v1_001 | cadmr_topic_reentry_topic_trip_budget_return_v1_007 | 0.967391 | 0.989639 | 0.996484 | 0.984505 |
| cadmr_topic_reentry_topic_spanish_lesson_return_v1_004 | cadmr_topic_reentry_topic_spanish_lesson_return_v1_010 | 0.957447 | 0.996343 | 0.996591 | 0.98346 |
| cadmr_stale_memory_stale_room_reservation_v1_003 | cadmr_stale_memory_stale_room_reservation_v1_009 | 0.959459 | 0.991906 | 0.991409 | 0.980925 |
| cadmr_compositional_memory_comp_study_exam_group_v1_003 | cadmr_compositional_memory_comp_study_exam_group_v1_009 | 0.945455 | 0.990481 | 0.991497 | 0.975811 |
| cadmr_goal_shift_goal_slide_summary_channel_v1_002 | cadmr_goal_shift_goal_slide_summary_channel_v1_008 | 0.946237 | 0.984333 | 0.993674 | 0.974748 |
| cadmr_stale_memory_stale_train_booking_time_v1_002 | cadmr_stale_memory_stale_train_booking_time_v1_008 | 0.907895 | 0.996469 | 0.995549 | 0.966637 |
| cadmr_goal_shift_goal_client_update_audience_v1_001 | cadmr_goal_shift_goal_client_update_audience_v1_007 | 0.913978 | 0.989028 | 0.987247 | 0.963418 |
| cadmr_stale_memory_stale_client_brief_deadline_v1_001 | cadmr_stale_memory_stale_client_brief_deadline_v1_007 | 0.891566 | 0.989148 | 0.990394 | 0.957036 |
| cadmr_goal_shift_goal_event_invite_scope_v1_004 | cadmr_goal_shift_goal_event_invite_scope_v1_010 | 0.9 | 0.982628 | 0.986817 | 0.956482 |
| cadmr_stale_memory_stale_editorial_outline_v1_004 | cadmr_stale_memory_stale_editorial_outline_v1_010 | 0.888889 | 0.98497 | 0.98745 | 0.95377 |
| cadmr_subject_referent_shift_subject_lab_schedule_vs_room_note_v1_003 | cadmr_subject_referent_shift_subject_lab_schedule_vs_room_note_v1_009 | 0.894118 | 0.977784 | 0.960217 | 0.944039 |
| cadmr_subject_referent_shift_subject_contract_file_vs_policy_v1_004 | cadmr_subject_referent_shift_subject_contract_file_vs_policy_v1_010 | 0.84507 | 0.980619 | 0.950863 | 0.925518 |

All 24 pairs above 0.90 are same-skeleton, within-category pairs. They cover 48 of 60 cases. Inspection confirms that differences are generally acknowledgement wording or a small final-query variant rather than different memory reasoning. This constitutes systematic near duplication even though the builder's maximum of two cases per skeleton was respected.
