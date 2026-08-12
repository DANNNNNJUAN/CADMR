Task: BENCH-T05K — Successor schema, release metadata, and source selection
Status: COMPLETE
Task type: BENCHMARK_REMEDIATION
Human approval required: NOT_REQUIRED
Authorization: Explicit repository-owner authorization for BENCH-T05K only
Output type: implementation and release-planning record; no manuscript prose

# Scope Completed

BENCH-T05K defines the `cadmr_bench_schema_v1_candidate` envelope and
read-only compatibility loader, records the v26-to-v27 migration contract,
selects one immutable source reference from each of 120 verified semantic
cores, excludes 360 surface-only variants from the planned source set, and
selects 24 cores for later counterfactual expansion. It creates no successor
dataset, final probe, final rubric, final factor annotation, final
counterfactual case, or split assignment.

# Approved Release Decisions Recorded

- Release ID: `cadmr_bench_v27_core_144_candidate`.
- Schema: `cadmr_bench_schema_v1_candidate`.
- Target: 144 cases: 120 source representatives, 24 new counterparts, 24
  counterfactual pairs, 96 unpaired cases, and 24 cases per category.
- Planned split: 48 development, 48 validation, and 48 hidden test; eight
  cases per category and eight counterfactual pairs per split.
- Later SUSPENDED target: 24 annotations in 18–24 cases, at least four
  categories and six subtypes, without forced equal category distribution.
- Review: one complete reviewer for 144 cases plus independent second review
  of hidden-test, counterfactual, SUSPENDED, substantially rewritten, and a
  stratified 20% sample of remaining low-risk cases.

# Implementation Summary

The successor schema requires an external release envelope, controlled
candidate states, 17 case fields, independent five-factor memory annotations,
dimension-specific rubrics, optional complete counterfactual metadata,
provenance, and non-final review status. It explicitly removes the overloaded
legacy `truth_status: irrelevant` value and prohibits deriving invalidity from
irrelevance.

The compatibility loader recognizes legacy v26/v0 lists, v0.1 lists, and
future v27 envelopes. It deep-copies cases and performs no migration or write.

The source selector verifies normalized semantic identity within every
four-case group and ranks candidates using structural validity, key-session
grounding, leakage flags, formatting integrity, lexical flags, anomalous
message repetition, and stable UID tie breaking.

# Selection Results

- Semantic cores verified: 120.
- Representatives selected: 120, with 20 per category.
- Surface variants excluded from the planned source set: 360; all remain in
  immutable v26.
- Counterpart cores selected: 24, exactly four per category.
- SUSPENDED-relevant selected cores: 18 across all six categories and eight
  trigger families. These are planning proposals only.

# Protected State

- V26: `SOURCE_SELECTED_NOT_APPROVED`.
- V27 dataset: `NOT_CREATED`.
- Candidate status: `SCHEMA_AND_SOURCE_SELECTION_COMPLETE`.
- Human review: `NOT_STARTED`.
- Experiment approval: `BLOCKED`.
- BENCH-T06: `NOT_STARTED`.

# Remaining Human Decisions

- TODO-HUMAN-DECISION: approve each proposed one-variable counterpart
  intervention before construction.
- TODO-HUMAN-DECISION: adjudicate final validity and temporal status for every
  legacy NOISE memory lacking deterministic evidence.
- TODO-HUMAN-DECISION: approve final rubric migration, Dim2 rewrites,
  SUSPENDED allocation, split assignments, and review sampling details in
  separately authorized tasks.
- TODO-HUMAN-DECISION: approve the final candidate checksum, judge
  configuration, human adjudication, release, and experiment authorization.

CITATION REQUESTS — SEND TO CHATGPT

None. This task contains repository-grounded schema and release-planning work,
not manuscript literature claims.

REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

Task ID: BENCH-T05K
Changed files: successor schema/selector modules; the v27 release-planning
directory; two focused test files; task-specific workflow authorization,
registries, history record, skill authorization text, and this task record.
Claims used: repository integrity and schema facts only; no manuscript claim.
Evidence sources: immutable v26, historical v0, v0.1 protocol reference,
BENCH-T05J audits, v26 quality/surface reports, existing schema and CADMR
terminology definitions.
Citation status: not applicable.
TODO markers: all listed human decisions remain open; dataset, review,
experiment, and release gates remain blocked.
Workflow target: BENCH-T05K COMPLETE; Section 03 TASK_DRAFTING; paper
SECTION_DRAFTING at 20.50%; BENCH-T05L unregistered; BENCH-T06 NOT_STARTED.
Validation: strict workflow validation passed with 0 errors and 0 warnings;
78 workflow, governance, source-integrity, schema, selection, compatibility,
progress, and BENCH-T06 gate tests passed.
Next recommended task: human review of the schema, selection, and intervention
plan, followed by separately authorized BENCH-T05L. Do not start it
automatically.
