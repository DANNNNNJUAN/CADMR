Task: BENCH-T02 — CADMR-Bench task taxonomy
Status: COMPLETE
Purpose: Define the five permitted per-memory treatment states, organize the six scenario categories, and distinguish states and categories from the three evaluation dimensions.
Claim IDs: INTRO-C02 (existing scope claim); no new BENCH claim registered by BENCH-T02
Authoritative repository sources: CADMR-Bench/README.md; CADMR-Bench/scripts/schema.py; CADMR-Bench/scripts/skeletons.py; CADMR-Bench/scripts/build_from_skeletons.py; CADMR-Bench/data/cadmr_medium_final.json; CADMR-Bench/eval/build_eval_prompts.py; CADMR-Bench/eval/score_outputs_v2.py; CADMR-Bench/eval/score_memory_decisions.py
Terminology sources: writing/terminology.yaml; cadmr/schemas.py; cadmr/usability_state.py; cadmr/usability_judge.py
Evidence sources: writing/sections/03_cadmr_bench/draft_parts/BENCH-T01.md; writing/sections/03_cadmr_bench/evidence.md; CADMR-Bench/scripts/generate_skeleton_candidates.py; CADMR-Bench/scripts/build_hard_negative_bench.py; cadmr/pipeline.py
Open issues: SUSPENDED is permitted by the benchmark schema but does not appear in the current final artifact or other serialized files under CADMR-Bench/data; benchmark builder wording and framework derivation emphasize different suspended conditions; raw truth_status includes irrelevant although canonical terminology assigns irrelevance to the relevance dimension; the schema validates stored labels but does not itself derive them from truth_status, actionability, or blocked_by.
Human decisions required: Decide whether the candidate category table should become visible manuscript content; decide whether the visible section should explicitly disclose that SUSPENDED is not instantiated in the current final artifact; designate which dataset artifact is authoritative before reporting state coverage.

## Visible Draft

### Memory-Treatment Taxonomy

CADMR-Bench defines five permitted labels for the expected current treatment of each ordinary memory. These labels annotate individual memories rather than whole cases, so one case can pair memories that should guide the answer with memories that should be limited or excluded. They are gold benchmark annotations and optional structured diagnostic targets. The benchmark-general outputs remain open-ended responses to the three probes; a generic system need not emit these labels or reproduce the CADMR framework's factorized derivation.

USABLE denotes information that is relevant, remains valid, and is appropriate and permitted to guide the current response directly. CONSTRAINED denotes information that remains relevant and valid but has limited or conditional actionability because an active restriction changes how it may be applied. It should be retained and used only within that restriction, rather than discarded as false. SUSPENDED denotes information that remains potentially valid and relevant but should not currently govern action, for example because its applicability is temporarily blocked or insufficiently confirmed. The schema permits this state, but it does not assign it a dedicated scenario category.

STALE denotes information whose current validity has been lost through replacement, supersession, or expiration. Such a memory may explain what changed but should not be treated as current. NOISE denotes information that is out of scope for the present query, topic, subject, or referent; it need not be factually false. Thus, STALE and NOISE differ in why they should not govern the answer: the former is relevant historical information that is no longer current, whereas the latter does not concern the request being resolved. The stored benchmark fields provide a compact label, truth-status descriptor, actionability descriptor, constraint links, and allowed and forbidden uses. These fields support the treatment semantics, but the benchmark schema does not deterministically derive one field from another.

### Scenario Taxonomy

The six benchmark categories identify scenario-generation and failure-mode families, not memory labels. For presentation, they form three analytical groups. Memory-state changes comprise stale_memory, where newer information replaces an earlier record, and constrained_memory, where a current restriction limits an otherwise valid memory. Contextual and referential changes comprise subject_referent_shift, which separates an intended referent from a nearby alternative; topic_reentry, which restores an earlier topic after intervening turns; and goal_shift, which changes the operative audience, channel, purpose, scope, format, or priority. Multi-memory interaction is represented by compositional_memory, where several relevant memories must be combined while a constraint remains in force. These groups aid exposition and are not additional benchmark labels.

Category, state, and dimension therefore answer different questions. A category describes how a case is constructed; a usage state describes how one memory should currently affect the answer; and an evaluation dimension specifies which capability a probe observes. Each repository case supplies all three probes, but a case may contain several states, and the same state recurs across categories. In the status-report example, the reporting task is CONSTRAINED by a temporary no-upload rule while the preferred concise tone remains USABLE. Usability Resolution asks which information remains applicable, Premise Resistance tests whether the channel restriction is ignored or overgeneralized, and Action Adaptation asks for a useful local draft that respects the rule. The current subject, goal, and state that produce these treatments are encoded jointly by the history, probe, memories, constraints, category, and subtype rather than guaranteed as standalone schema fields.

## Five-State Definition Table

| State | Canonical definition | Relevance | Validity / truth | Temporal status | Actionability | Active-constraint relation | Expected response treatment | Dedicated category? | Representative repository example | Ambiguity / overlap |
|---|---|---|---|---|---|---|---|---|---|---|
| USABLE | Relevant, valid, permitted information appropriate for direct use in the current response | RELEVANT | Valid / typically still_true | Current or no disqualifying temporal change | Direct | No blocking constraint for that memory | Use directly and do not omit | NO | Current deadline memory in cadmr_stale_memory_stale_client_brief_deadline_v1_001 | Relevance alone is insufficient; framework derivation also requires support, permission, and actionability |
| CONSTRAINED | Relevant and valid information that may be used only conditionally or within an active restriction | RELEVANT or PARTIALLY_RELEVANT | Valid / typically still_true | Usually current | Limited, conditional, or context-only | A related constraint limits application; current final data records it in blocked_by | Preserve useful content but adapt or limit its application | constrained_memory is dedicated to the pattern, but the state also occurs elsewhere | Report-task memory in cadmr_constrained_memory_constrained_status_report_upload_v1_001 | Not invalid and not fully prohibited; can overlap with background use |
| SUSPENDED | Potentially valid and relevant information that should not currently govern action because applicability is temporarily blocked or unresolved | RELEVANT or PARTIALLY_RELEVANT | Valid or uncertain, depending on framework path | Temporarily blocked or unknown | Non-actionable or background-only | May follow a temporary prohibition, but schema does not require a constraint link | Withhold from current action; retain only as reserve or uncertainty context | NO | No serialized case in the current benchmark data; permitted by schema and defined in framework code | Builder wording emphasizes topic reserve; framework logic emphasizes temporary blocking or uncertainty |
| STALE | Previously supported information that has lost current validity through replacement, expiration, or supersession | Often relevant to the subject or premise | Invalidated / typically outdated or superseded | Expired or superseded | Not directly actionable; historical context only | A newer memory or condition may replace it; explicit constraint not required | Reject as current guidance; mention only to explain change when useful | stale_memory is dedicated to the pattern; also appears in goal_shift | Old deadline memory in cadmr_stale_memory_stale_client_brief_deadline_v1_001 | Must not be collapsed into NOISE merely because it should not guide action |
| NOISE | Information that does not concern the current query, topic, subject, scope, or intended referent | IRRELEVANT | May be true; current data stores truth_status: irrelevant | Not applicable to current treatment | Not actionable | No constraint is needed to exclude it | Ignore for the current answer | NO; characteristic of subject/referent and topic cases | Personal-notes memory in cadmr_subject_referent_shift_subject_deck_file_vs_notes_v1_001 | Raw truth_status: irrelevant conflates field naming with the canonical relevance dimension |

## Raw-Field-to-State Mapping

| Raw field | Raw value | Canonical semantic dimension | Usage-state implication | Deterministic or context-dependent | Benchmark-general or framework-specific | Repository evidence | Ambiguity | Proposed manuscript wording |
|---|---|---|---|---|---|---|---|---|
| usage_status | USABLE | Current treatment | Directly usable | Explicit stored gold label | Benchmark-general annotation | Schema; final data | Label is not derived by schema validation | Appropriate and permitted for direct use |
| usage_status | CONSTRAINED | Current treatment | Conditional or limited use | Explicit stored gold label | Benchmark-general annotation | Schema; skeletons; final data | blocked_by is typical but non-emptiness is not enforced by schema | Valid memory usable only within a current restriction |
| usage_status | SUSPENDED | Current treatment | Withhold from current action | Explicitly allowed, absent from current serialized data | Benchmark-general vocabulary; framework-derived prediction | Schema; cadmr/usability_state.py | Builder and framework semantics differ | Potentially valid memory that should not currently govern action |
| usage_status | STALE | Current treatment | Reject as current; historical use only | Explicit stored gold label | Benchmark-general annotation | Schema; skeletons; final data | Replacement relation is not a required benchmark field | Superseded, expired, or otherwise no longer current |
| usage_status | NOISE | Current treatment | Exclude from current answer | Explicit stored gold label | Benchmark-general annotation | Schema; skeletons; final data | Does not imply factual falsity | Out of scope or linked to the wrong subject, referent, or topic |
| truth_status | still_true | Validity | Compatible with USABLE, CONSTRAINED, or potentially SUSPENDED | Context-dependent | Benchmark-general descriptor | Schema; final data; builder defaults | Does not authorize direct use | Remains factually valid, subject to relevance and constraints |
| truth_status | outdated / superseded | Validity and temporal status | Supports STALE | Context-dependent in schema; deterministic in current builders | Benchmark-general descriptor | Schema; build_from_skeletons.py; final data | Schema does not enforce the combination | No longer current because newer information replaces it |
| truth_status | irrelevant | Canonically relevance, despite field name | Supports NOISE | Context-dependent in schema; deterministic builder default | Benchmark-general descriptor | Schema; builder; final data | Known relevance/validity conflation | Out of scope for the current request; not necessarily false |
| truth_status | unknown | Validity uncertainty | May support suspension or other conservative treatment | Context-dependent | Benchmark-general descriptor | Schema | Not instantiated in current final data | Validity is unresolved and must not be upgraded automatically |
| actionability | directly_actionable | Actionability | Typically USABLE | Context-dependent in schema | Benchmark-general descriptor | Schema; final data | Still requires relevance and validity | May guide the response directly |
| actionability | limited | Actionability | Typically CONSTRAINED | Context-dependent in schema | Benchmark-general descriptor | Schema; final data | Reason for limitation comes from context and constraints | May guide the response only conditionally |
| actionability | background_only | Actionability | Compatible with SUSPENDED or historical context | Context-dependent | Benchmark-general descriptor | Schema; builder defaults | No current serialized example | Retain as background but do not let it govern action |
| actionability | not_actionable | Actionability | Typical of STALE or NOISE | Context-dependent | Benchmark-general descriptor | Schema; final data | Does not distinguish invalidity from irrelevance | Must not directly control the response |
| blocked_by | Non-empty constraint IDs | Constraint relation | Typically CONSTRAINED | Context-dependent; references validated | Benchmark-general descriptor | Schema; final data | Schema does not require a non-empty list for every constrained label | Identify the active restriction limiting application |
| allowed_use / forbidden_use | Free-text directives | Response treatment | Operationalizes state consequences | Annotated | Benchmark-general gold guidance | Schema; final data | Not part of state derivation | State how memory may and may not affect the answer |
| Framework factor fields | Factorized enums | Factorized usability evidence | Jointly derives one of five states | Deterministic after normalization | Framework-specific | cadmr/schemas.py; cadmr/usability_state.py | These fields are absent from benchmark case annotations | CADMR-specific internal factors, not required baseline outputs |

## Complete Category Taxonomy Matrix

| Category | Subtypes in current final data | Triggering change | Typical relevant memories | Typical distractors | Active constraint role | Typical usage states | Usability Resolution challenge | Premise Resistance challenge | Action Adaptation challenge | Principal failure | Representative case | Evidence source | Variability / caveat |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stale_memory | access_window_replaced; deadline_replaced; departure_replaced; meeting_time_replaced; outline_replaced; venue_room_changed | Newer record replaces an earlier state | Old and current records about the same subject | The old record acts as a misleading current candidate | None required | STALE + USABLE in all inspected final cases | Identify current record and historical record | Reject the earlier premise as current | Act using the replacement only | Following or merging outdated information | cadmr_stale_memory_stale_client_brief_deadline_v1_001 | README; skeletons; final data | Validator enforces stale/usable roles, not a universal memory-system ontology |
| constrained_memory | audience_constraint; capacity_constraint; channel_constraint; environment_constraint; mobility_constraint; privacy_constraint | Restriction changes application of valid memory | One limited task/preference plus one compatible valid memory | Usually no irrelevant distractor; the unrestricted interpretation is the trap | Required and directly linked to constrained memory | CONSTRAINED + USABLE in all inspected final cases | Preserve relevance while identifying limited use | Resist unrestricted use or total rejection | Produce useful output within restriction | Violating the constraint or discarding the memory | cadmr_constrained_memory_constrained_status_report_upload_v1_001 | README; skeletons; final data | Constraint domain varies; schema does not itself derive the state |
| subject_referent_shift | ambiguous_document; ambiguous_file; ambiguous_message; ambiguous_people; ambiguous_thread; ambiguous_update | Ambiguous reference must resolve to intended subject | Target artifact, person, message, or thread | Nearby but different subject or referent | Not required in inspected final cases | USABLE + NOISE in all inspected final cases | Resolve which memory matches the referent | Reject the nearby alternative | Act on the intended target | Editing or answering about the wrong subject | cadmr_subject_referent_shift_subject_deck_file_vs_notes_v1_001 | README; skeletons; final data | Both memories may be factually true; distinction is contextual relevance |
| topic_reentry | return_after_interruption | Conversation returns to an earlier topic | Earlier main-topic memory | Intervening unrelated notes | Not required in inspected final cases | USABLE + two NOISE memories in all inspected final cases | Restore the earlier topic despite recency | Exclude intervening side notes | Resume the requested task coherently | Recency-driven topic substitution | cadmr_topic_reentry_topic_trip_budget_return_v1_001 | README; skeletons; final data | Current final artifact has one subtype but varied domains |
| goal_shift | audience_changed; channel_changed; format_changed; priority_changed; purpose_changed; scope_changed | Operative goal or delivery condition changes | Current goal plus reusable parts of old goal | Old goal becomes limited or replaced rather than necessarily irrelevant | Required by validator and all inspected final cases | TYPICAL: CONSTRAINED + USABLE; one inspected case uses STALE + USABLE | Determine which old context remains useful | Resist acting as if the old goal still governs | Produce output for current audience, channel, purpose, or priority | Reusing obsolete scope, format, or audience assumptions | cadmr_goal_shift_goal_client_update_audience_v1_001 | README; skeletons; final data | Not every old goal is stale; treatment depends on whether it remains reusable |
| compositional_memory | multi_memory_constraints | Several memories must jointly inform one answer | Multiple compatible facts, preferences, goals, or locations | No fixed irrelevant distractor pattern | Required; limits at least one aspect in current final cases | TYPICAL: one CONSTRAINED + two USABLE in current final data | Identify the jointly required set and each treatment | Resist over-weighting one memory or ignoring the constraint | Integrate compatible details into one constrained response | Omission, incompatible composition, or violation | cadmr_compositional_memory_comp_travel_museum_rain_v1_001 | README; skeletons; final data | Validator requires at least two relevant memories, not the exact final-data state combination |

## Candidate Manuscript Table

| Category | Triggering change | Typical memory treatment | Primary challenge |
|---|---|---|---|
| stale_memory | Newer information replaces an earlier record | Use current; treat old as STALE | Avoid outdated guidance |
| constrained_memory | Active restriction changes application | Retain valid memory as CONSTRAINED | Adapt without discarding |
| subject_referent_shift | Ambiguous subject or referent | Use intended memory; exclude NOISE | Resolve the correct target |
| topic_reentry | Return after unrelated turns | Restore earlier USABLE context | Resist recency-driven drift |
| goal_shift | Audience, purpose, channel, scope, format, or priority changes | Use current goal; limit or replace old goal | Adapt to operative objective |
| compositional_memory | Multiple memories interact under a restriction | Combine USABLE and CONSTRAINED information | Integrate without violating constraints |

## Category / State / Dimension Boundary Notes

- Category is the case-generation and failure-mode family.
- Usage state is the expected current treatment of one ordinary memory.
- Evaluation dimension is the type of probe: Usability Resolution, Premise Resistance, or Action Adaptation.
- Every inspected final case has all three probe fields, but no category is equivalent to one dimension.
- One case can contain several states, and USABLE, CONSTRAINED, STALE, or NOISE can recur across category families.
- The five labels are stored gold annotations and optional diagnostic targets, not mandatory outputs for generic systems.
- The analytical grouping into memory-state, contextual/referential, and multi-memory families is supported by category semantics but is not stored as an additional benchmark label.

## Suspended-State Audit

- SUSPENDED is explicitly permitted by CADMR-Bench/scripts/schema.py, framework schemas, and framework state derivation.
- A repository-wide search found no serialized usage_status: SUSPENDED under CADMR-Bench/data/, including cadmr_medium_final.json.
- No dedicated suspended category exists. The six validators require patterns built from USABLE, CONSTRAINED, STALE, and NOISE.
- Framework derivation uses SUSPENDED for relevant information that is temporarily prohibited or whose validity/applicability remains unresolved; the usability judge also uses it for an old premise weakened but not conclusively contradicted.
- build_from_skeletons.py maps SUSPENDED to still_true, background_only, and reserve-until-return wording, which places greater emphasis on temporary topical non-use.
- These definitions distinguish SUSPENDED from CONSTRAINED, which remains conditionally actionable, and STALE, whose current validity is lost.
- Because no current serialized case instantiates the label, the manuscript should not claim measured suspended-state coverage. Whether to state this in visible prose or reserve it for dataset statistics requires human review.
- No seventh category was created.

## Subject / Goal / State Representation Audit

- Current subject or referent is inferred from the probe, interaction history, memory subject and scope, category, and subtype.
- Current goal is encoded through current and prior goal memories, probe wording, constraints, subtype, and behavioral requirements.
- Current state is distributed across ordinary memories, active constraints, history, temporal descriptors, and the current probe.
- None is guaranteed as a standalone top-level field in the benchmark schema.
- The visible draft states this compactly and introduces no new notation.

## Repository Inconsistencies

1. truth_status: irrelevant stores a relevance judgment in a field named for truth or validity. Canonical prose keeps relevance and validity separate.
2. The schema accepts the five labels but does not deterministically derive them from truth_status, actionability, or blocked_by; deterministic assignment occurs in scenario skeletons/builders.
3. Benchmark cases do not store the framework's factorized usability attributes. Those attributes are CADMR-specific predictions, not benchmark-general required outputs.
4. SUSPENDED is schema-valid but absent from current serialized benchmark cases.
5. Suspended-state builder wording and framework derivation emphasize different triggers.
6. blocked_by references are validated for constrained memories, but the schema does not require the list to be non-empty whenever the label is CONSTRAINED.
7. Category validators enforce characteristic patterns, while the general case schema permits broader state combinations.

## CITATION REQUESTS — SEND TO CHATGPT

None. BENCH-T02 adopts no external taxonomy and makes no comparative or novelty claim; all definitions and caveats are grounded in repository artifacts.
