Task: BENCH-T05L — Factorized annotation migration and SUSPENDED coverage
Status: COMPLETE
Task type: BENCHMARK_REMEDIATION
Dependency: BENCH-T05KR2 COMPLETE
Authorization: Explicit repository-owner authorization for BENCH-T05L only
Gating: no
Auto-recommend: false

# Scope Completed

BENCH-T05L creates a non-mutating five-factor annotation overlay for all 120
selected v26 representatives, freezes structured factor-transition plans for
the 24 owner-approved counterparts, and selects and designs six SUSPENDED
enrichment singletons from unpaired representatives. It creates no final
successor dataset, dialogue history, final probe, behavioral rubric, split
assignment, model output, experimental result, or manuscript prose.

# Source Integrity

- v26 SHA-256: `9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108`.
- v0 SHA-256: `da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e`.
- v0.1 SHA-256: `965e25eca7f929adf3fc79e2989bdc807e9b2907b4d58735629cedf89ee579cc`.
- All three hashes passed before and after migration.
- The source selection and authoritative counterpart-core selection manifests
  remain unchanged.

# Representative Migration

- Representative cases: 120.
- Ordinary memories represented exactly once: 294.
- Source states: USABLE=154, CONSTRAINED=59, STALE=21, NOISE=60.
- Migration confidence: DETERMINISTIC=80, RULE_SUPPORTED=154,
  HUMAN_REVIEW_REQUIRED=60.
- Controlled-factor errors: 0.
- Factor/state compatibility errors: 0.
- NOISE review queue: 60; each uses provisional validity NOT_ASSESSED and
  temporal status UNCERTAIN rather than inferring INVALID from irrelevance.

# Approved Counterpart Factor Plan

- Planned counterpart transitions: 24, exactly four per category.
- Planned SUSPENDED annotations: 12.
- Every transition remains HUMAN_REVIEW_REQUIRED and construction-not-started.
- KR-04 uses the approved temporary publication embargo and targets SUSPENDED.
- KR-05 uses approved overflow capacity and targets CONSTRAINED -> USABLE.
- KR-11 reinstates sightseeing as CONSTRAINED under the unchanged early-workshop
  restriction.
- KR-18 explicitly selects the competing referent and exchanges USABLE/NOISE.
- KR-06, KR-07, KR-08, and KR-19 use the owner-approved replacement cores and
  exact source UID suffixes `_063`, `_024`, `_052`, and `_002`.

# SUSPENDED Enrichment

- SE-01: `goal_manager_update_to_action_list_v1`; goal_shift; pending approval.
- SE-02: `goal_workshop_outline_to_handout_v1`; goal_shift; future activation.
- SE-03: `topic_client_note_return_v1`; topic_reentry; temporary pause.
- SE-04: `topic_research_plan_return_v1`; topic_reentry; unavailable prerequisite.
- SE-05: `comp_manager_action_list_launch_v1`; compositional_memory; awaiting confirmation.
- SE-06: `subject_airport_pickup_vs_weather_note_v1`; subject_referent_shift; unresolved referent.

The six singletons come from the 96 unpaired representatives, use six distinct
trigger families, preserve the required 2/2/1/1 category distribution, include
concrete reactivation conditions, and remain HUMAN_REVIEW_REQUIRED. They are
not counterfactual pairs and do not increase the planned case count.

# Coverage Projection

- Current source annotations: USABLE=154, CONSTRAINED=59, STALE=21, NOISE=60.
- Planned counterpart target annotations: USABLE=21, CONSTRAINED=8, STALE=4,
  SUSPENDED=12, NOISE=12.
- Enrichment delta within the 120 source cases: USABLE=-6, SUSPENDED=+6.
- Projected final 144-case annotations: USABLE=169, CONSTRAINED=67, STALE=25,
  SUSPENDED=18, NOISE=72.
- Minimum SUSPENDED threshold 18: met.
- Preferred SUSPENDED target 24: not met and reported separately.
- SUSPENDED categories: five; trigger families: six; all planned items include
  reactivation conditions.

These counts are projections because later authorized construction and human
review may change memory cardinality or factor decisions.

# Remaining Review

- TODO-HUMAN-DECISION: adjudicate validity and temporal status for 60 legacy
  NOISE memories.
- TODO-HUMAN-DECISION: review all 24 counterpart transitions and six singleton
  designs against later inserted history evidence.
- TODO-HUMAN-DECISION: resolve the KR-17 asymmetric ambiguity plan before final
  case construction.
- TODO-HUMAN-DECISION: decide whether six additional genuine SUSPENDED
  annotations are scientifically warranted to reach the preferred target.
- BLOCKED: final case construction, final probes/rubrics, splits, release,
  experiments, and BENCH-T06 remain outside this authorization.

# Protected State

- Candidate status: FACTOR_MIGRATION_AND_SUSPENDED_PLAN_COMPLETE.
- Successor dataset: NOT_CREATED.
- Factor review: PENDING.
- Human review: NOT_STARTED.
- Experiment approval: BLOCKED.
- BENCH-T05M: not registered or started.
- BENCH-T06: NOT_STARTED.
- Section 03: TASK_DRAFTING.
- Paper: SECTION_DRAFTING at 20.50%.

CITATION REQUESTS — SEND TO CHATGPT

None. This task contains repository-grounded benchmark migration and planning
records, not manuscript literature claims.

REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

Task ID: BENCH-T05L. Changed files: task-specific authorization/workflow files,
one factor-migration module, focused tests, candidate release planning metadata,
six factor-migration artifacts, three counterpart-planning artifacts, five
SUSPENDED-enrichment artifacts, and this task record. Evidence: immutable v26,
v0, v0.1, 120-representative manifest, approved 24-row factor plan, successor
schema controls, and BENCH-T05J/K/KR/KR2 records. Human review remains required
for 60 NOISE memories, 24 transitions, six singleton designs, and KR-17's
ambiguity treatment. Workflow target: BENCH-T05L COMPLETE; candidate planning
status updated; dataset absent; review and experiment gates closed; progress
unchanged. Next recommended task: human factor review and plan audit before any
separately authorized BENCH-T05M construction task.
