# CADMR Codex Instructions

## Scientific Writing Workflow Rules

Human-controlled decisions:

- research questions;
- hypotheses;
- benchmark definitions;
- experimental protocol;
- primary metrics;
- paper contributions;
- scientific claims;
- target venue;
- final paper structure;
- final interpretation;
- final wording.

Codex must not:

- run experiments;
- modify model logic;
- modify benchmark logic during ordinary writing tasks or outside an explicitly
  authorized `BENCHMARK_REMEDIATION` contract;
- modify scoring logic during ordinary writing tasks or outside an explicitly
  authorized `BENCHMARK_REMEDIATION` contract;
- edit raw results;
- invent numbers;
- infer missing values;
- replace missing values with zero;
- invent citations;
- invent authors, titles, venues, years, DOI values, or BibTeX;
- claim statistical significance without an actual statistical test;
- present oracle results as deployable;
- conceal negative findings;
- directly modify Overleaf;
- mark a section WORKING_DRAFT_APPROVED or FINAL_APPROVED without the corresponding explicit human approval;
- skip required section-review stages.

Codex may:

- inspect verified repository facts;
- plan sections;
- draft task-level content;
- merge section content;
- generate LaTeX fragments;
- generate tables and captions;
- audit claims, numbers, citations, terminology, and structure;
- simulate reviewers;
- recommend the next writing task.

## Human-approved benchmark remediation

Benchmark data, schemas, builders, evaluators, scorers, experiments, and
results remain protected by default during scientific-writing tasks.

A registered `BENCHMARK_REMEDIATION` task may modify benchmark-specific
implementation files only when all of the following hold:

- the repository owner has explicitly approved the exact task ID;
- the task contract declares permitted and prohibited paths;
- a frozen source release and checksum are recorded and remain immutable;
- changes produce a distinct successor candidate rather than overwrite the
  source release;
- manuscript prose, existing results, and unrelated scientific code remain
  protected;
- formal experiments and final release approval remain blocked;
- automated validation and a pending human-review packet are required; and
- the task does not advance scientific-writing progress.

The currently authorized remediation task is:

- `BENCH-T05I` — Successor benchmark release implementation.
- `BENCH-V28-CORE-PROD-W02-R3` — Wave-002 partial integration and three
  replacement pipelines, subject to its exact fail-closed contract.
- `BENCH-V28-CORE-PROD-W02-R3B` — Wave-002 authority selection, predecessor
  lifecycle closure, and authority-only preflight rerun.
- `BENCH-V28-CORE-PROD-W02-R3-RESUME` — Integrate and case-level freeze 45
  accepted Wave-002 cases and prepare three replacement candidates for pending
  real-human review.
- `BENCH-V28-CORE-PROD-W02-R3C` — Apply the sponsor-finale human authority,
  construct a non-semantic v2.1 normalization overlay, and prepare three
  replacement candidates plus any normalization exceptions for pending
  real-human review.
- `BENCH-V29-HYBRID-LONG420-PRODUCTION-R4-COMPLETE-REMEDIATION` — Rebuild the
  R2 Long-420 candidate as a distinct, fail-closed R4 successor with preserved
  source sessions, disjoint target/distractor contracts, complete criteria,
  grouped surface-leakage gates, and all-PENDING human review.
- `BENCH-V29-R5-LONG420-CEC-PAIR-CONTRACT-COMPLETE-R1` — Add explicit,
  fail-closed CEC pair-contract coverage to the checksum-bound R5 Long-420
  candidate while preserving all benchmark semantics.
- `EVAL-V29-R5-LONG420-CEC-R1-PILOT30-GPT54MINI-BUDGETED-BASELINE-R1` — Run
  the owner-authorized balanced nonblocked Pilot-30 GPT-5.4-mini
  evidence-budgeted baseline and frozen repeated Judge diagnostic.
- `BENCH-V29-R5-LONG420-TCA-CONTRACT-AND-EVALUATOR-R1` — Add sidecar TCA
  contracts and an independent fail-closed evaluator while preserving the
  checksum-bound Long-420 benchmark and every historical evaluator.

The repository owner separately authorizes
`BENCH-V29-R5-LONG420-TCA-CONTRACT-AND-EVALUATOR-R1` to read the immutable R5
Long-420 candidate and the checksum-bound CEC-R1 contracts, correspondence
registry, and audit. It may write only a distinct task-local TCA contract
candidate, independent deterministic evaluator, tests, reports, checksums,
singleton/exclusion manifests, and an all-`PENDING` human-review queue. The
Long-420 cases, CADMR core, CADMR-AE-v1.2, historical evaluators and results,
releases, and manuscript prose remain protected. No network or model calls are
authorized. Formal TCA scoring must fail closed unless each included pair has
explicit human semantic approval; nonblocked `PENDING` pairs may be used only
in diagnostic mode.

The repository owner separately authorizes
`BENCH-V29-R5-LONG420-CEC-PAIR-CONTRACT-COMPLETE-R1` to read the checksum-bound
R5 Long-420 candidate and write only a distinct task-local successor, 168 pair
contracts, explicit correspondence records, audits, tests, checksums, and an
all-`PENDING` 252-unit review queue. R5, CADMR core, evaluators, historical
results, releases, and manuscript prose remain protected. The task may not use
network or model calls and must fail closed on wording-only action deltas,
dialogue/gold conflicts, or inconsistent policy/action/invariant contracts.

The repository owner separately authorizes
`BENCH-V29-HYBRID-LONG420-PRODUCTION-R4-COMPLETE-REMEDIATION` to use the
checksum-bound R2 Long-420 candidate as the immutable semantic source and R3
only as read-only failure evidence. It may write the distinct R4 task-local
candidate, reports, tests, surface requests/responses, and all-PENDING review
materials; register this authorization in repository governance; and use
OpenRouter `openai/gpt-5.4-mini` only for label-blind surface naturalization.
No model request may contain memory or constraint identifiers, target or
distractor labels, usage states, policies, gold labels, criteria, rubrics, or
action envelopes. R2, R3, Pilot-30, Core-480, CADMR core, evaluators, existing
results, releases, and manuscript prose remain protected. R4 must fail closed
unless all 420 cases, category balance, source-session preservation,
target/distractor disjointness, criterion completeness and evidence integrity,
counterpart one-delta, and grouped surface-leakage gates pass. Human decisions
must remain `PENDING`; no automatic release promotion is authorized.

The repository owner authorizes BENCH-T05I to implement a successor
CADMR-Bench candidate release, including necessary changes to benchmark
schemas, skeletons, builders, naturalization, quality gates, prompt builders,
response scorers, structured-decision scorers, evaluation configuration,
tests, and candidate release artifacts.

This authorization is limited to the registered `BENCH-T05I` contract and the
remediation requirements recorded in `BENCH-T05` and `BENCH-T05I`.
`BENCH-T05I` may modify only the benchmark-specific implementation and workflow
files declared by that contract. It may not:

- overwrite `CADMR-Bench/data/cadmr_medium_final.json`;
- change the frozen v0 checksum, manifests, reports, or release history;
- modify approved Introduction or Related Work prose;
- rewrite `BENCH-T01` through `BENCH-T05` historical drafts;
- modify existing model results or verified bibliography metadata;
- run formal model inference or experiments;
- mark human review complete or approve the successor for experiments;
- start `BENCH-T06`; or
- modify unrelated framework or scientific code.

Future remediation tasks require separate explicit repository-owner approval.
Changing a task type or editing a task's own metadata does not grant
authorization.

The repository owner separately authorizes
`PAPER-SECTION03-EVIDENCE-BOUNDED-DRAFT-COMPLETION` only to complete the
Section 3 working draft from the locked Core-480 release, PASS Core post-lock
audit, locked Long-v7R3-derived protocol, frozen Section 3 evidence package,
and existing approved citations. It may modify Section 3 prose, task-local
tables and figure source, workflow governance records, and an all-pending
real-human review package. Long generation, Section 4, benchmark and evaluator
changes, experiments, results, citations, bibliography, Overleaf, human
approval, and final approval remain protected.

The repository owner separately authorizes
`PAPER-SECTION03-CROSS-BENCHMARK-SCIENTIFIC-REVIEW-AND-REVISION` only to
compare the completed evidence-bounded Section 3 with verified architectural
principles from named memory benchmarks, create a distinct CADMR-specific
revision candidate, and prepare an all-pending ten-unit real-human review
package. It may modify task-local Section 3 prose, tables, figure sources,
tests, and workflow governance records. It must preserve the authoritative
working draft and all benchmark, protocol, Section 4, evaluator, experiment,
result, citation, bibliography, and Overleaf sources; it may not generate
Long-480 or infer human or final approval.

The repository owner separately authorizes
`PAPER-SECTION03-CROSS-BENCHMARK-HUMAN-ADOPTION` only to materialize the ten
explicit human decisions over the cross-benchmark Section 3 review, apply the
four exact owner-authored corrections, and create a distinct human-adopted
revision candidate. The authoritative working draft and prior revision package
must remain unchanged. This task may update task-local review decisions,
candidate prose, tables, figure source, tests, and workflow governance records;
it may not approve Section 3, merge the candidate, modify Section 4, generate
Long-480, alter benchmarks or protocols, run experiments, change results or
citations, or export to Overleaf.

The repository owner separately authorizes
`REAL-HUMAN-SECTION03-MODELING-METRICS-APPENDIX-WORKING-DRAFT-ADOPTION` only
to promote the checksum-bound Section 03.1-3.4 candidate byte-identically and
to combine the checksum-bound modeling/metrics Appendix B/E candidate with the
already approved Long-30 Appendix B/E working draft. The Appendix operation is
limited to deterministic title merging, subsection ordering, and subsection
renumbering; all approved scientific paragraphs, data, citations, and Long-30
content must be preserved. Section 03.5 remains deferred until Long-480. Final
approval, Overleaf readiness, Long-480 generation, evaluator implementation,
experiments, results, citations, bibliography, and Section 04 prose remain
protected.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-FINAL3PAIR-REPLACEMENT` to consume only the
checksum-bound FINAL31 human-review queue, apply the explicitly listed and
subsequently UID-corrected decisions and bounded corrections, freeze 25 passing
records, and generate replacements only for `PAIR-016`, `PAIR-045`, and
`PAIR-064` after exact UID and pair-level authority reconciliation succeeds.
Any queue-hash, UID, pair-membership, or correction-payload mismatch must fail
closed before corrections, freezes, or replacement jobs. The 389 predecessor
freezes, Factory lock, Long generation, evaluators, experiments, results,
citations, bibliography, and manuscript remain protected.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-PAIR016-FRESH-SUCCESSOR` to preserve the 414
frozen Factory records and the pending `PAIR-045`/`PAIR-064` queue while making
at most three fresh atomic Author/Reviewer attempts for `PAIR-016` only. Each
attempt must preserve the authoritative constrained-memory HARD ONE_DELTA
contract, four-memory correspondence, three probes, and zero Reviewer-added
core evidence. A Reviewer-final pair may receive one read-only advisory audit
and enter a two-record all-`PENDING` human queue. The task must not reuse prior
PAIR-016 designs, fabricate approval, lock Factory-420, start Long generation,
or modify evaluators, experiments, results, citations, bibliography, or
manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-PAIR016-OWNERSEEDED-FINAL` to materialize the
checksum-bound PAIR-045 and PAIR-064 decisions, apply only the four declared
PAIR-064 schema writes, freeze those four validated records, and author one
deterministic owner-seeded PAIR-016 radio-astronomy bulletin pair. It may launch
one independent Reviewer and one read-only advisory Auditor, and may create only
an all-`PENDING` two-record PAIR-016 human queue. The 414 predecessor freezes,
approved histories, Factory lock, Long generation, evaluators, experiments,
results, citations, bibliography, and manuscript remain protected.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-FINAL-LOCK` to apply the checksum-bound atomic
PAIR-016 `CORRECT_AND_CONFIRM` decision, rebuild only its deterministic
criterion dependencies, validate the complete Factory-420 composition, and,
only if every declared gate passes, lock Factory-420 and assemble the locked
Core-480 release from the authoritative Core-60 and Factory-420 inputs. The
task must fail closed as `REVISION_REQUIRED` without creating locked releases
when any protected source, factor/state/policy, pair, composition, or reference
gate fails. It may not modify the prior 418 freezes, generate Long histories,
or modify evaluators, experiments, results, citations, bibliography, or
manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-F420-0246-FINAL-SUCCESSOR` to consume only the
checksum-bound three-record FINAL3 human-review queue, materialize exactly two
`CONFIRM_PROPOSED` and one `REJECT_AND_REPLACE` decisions, freeze `F420-0298`
and `F420-0245` without semantic change, preserve the `F420-0246` rejection,
and run a twelve-concept, three-independent-novelty-judge fresh successor
pipeline for `F420-0246` only. The successor must remain real-human `PENDING`.
It must not modify the source FINAL3 package, lock Factory-420 or Core-480,
generate Long histories, or modify evaluators, experiments, results, citations,
bibliography, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-CORE480-FINAL-LOCK` to materialize the checksum-bound
`CONFIRM_PROPOSED` decision for `cadmr-f420-0246-final-successor-a1` without
semantic change, freeze the final Factory record, and lock Factory-420 plus
Core-480 only after all declared count, memory-quota, pair, split, reference,
and source-immutability gates pass. The task must fail closed on any mismatch
and may not regenerate cases, generate Long histories, run evaluators or
experiments, or modify results, citations, bibliography, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-LONG-NATURALIZATION-V2` to create a non-destructive natural-language
overlay for the twelve checksum-bound, human-rejected v28 pilot histories. It
may rewrite only flagged `IRRELEVANT_NOISE/NONE` language and append
semantically inert turns to meet the declared message-count distribution.
Session IDs, order, timestamps, role labels, semantic effects, memory states,
policies, probes, and execution-critical evidence remain immutable. The output
must remain non-authoritative with human spot check `PENDING`; Long-480,
evaluators, experiments, results, citations, bibliography, and manuscript prose
remain protected.

The repository owner separately authorizes
`BENCH-V28-LONG-NATURALIZATION-V2-PILOT-AUDIT` only to perform a read-only
naturalness and semantic-preservation audit of the checksum-bound twelve-history
Long-v2 overlay. It may write reports and AI-only recommendations under
`long_v2_naturalized/pilot_audit/`; it may not alter histories, timestamps,
human decisions, Core-480, generate Long-480, run evaluators or experiments, or
modify results, citations, bibliography, or manuscript prose.

The repository owner adopts the v2 pilot-audit conclusion, rejects that pattern
for Long-480 scaling, and separately authorizes
`BENCH-V28-LONG-NATURALIZATION-V3-SUCCESSOR-PILOT` to create a distinct
twelve-history semantic-aware successor pilot from the original histories.
All v2 artifacts and 24 PENDING cards remain immutable provenance. Human review
of v3 remains PENDING; Long-480, Core-480, evaluators, experiments, results,
citations, bibliography, and manuscript prose remain protected.

The repository owner adopts the checksum-bound independent review of the v3
pilot, rejects its four- and six-message expansion pattern for Long-480 scaling,
and separately authorizes
`BENCH-V28-LONG-NATURALIZATION-V4-NECESSITY-FIRST-PILOT` to create a distinct
twelve-history successor. It may preserve the passing v3 noise and timestamp
naturalization, apply only the declared Marcus-closet grammar correction, and
reconsider exactly 174 expanded sessions under a default two-message policy and
two independent read-only necessity reviews. All v2/v3 artifacts and PENDING
cards remain immutable. V4 human review remains PENDING; Long-480, Core-480,
evaluators, experiments, results, citations, bibliography, and manuscript prose
remain protected.

The repository owner adopts the checksum-bound 42-card Long-v4 review, rejects
the v4 two-message surface pattern for Long-480 scaling, and separately
authorizes `BENCH-V28-LONG-NATURALIZATION-V5-SURFACE-ONLY-PILOT` to create a
distinct twelve-history surface-only successor. It must preserve the v4
two-message structure, timestamps, semantic fields, task answers, and
counterpart invariants while replacing cross-history template language and
unsupported option-selection behavior. All v2/v3/v4 histories, review files,
and checksum files remain immutable provenance. Every v5 human decision must
remain `PENDING`; Long-480, Core-480, evaluators, experiments, results,
citations, bibliography, and manuscript prose remain protected.

The repository owner adopts the fail-closed Long-v5 result and separately
authorizes `BENCH-V28-LONG-NATURALIZATION-V6-DIALOGUE-PLANNED-PILOT` to build a
24-history necessity-certified successor pilot from the checksum-bound locked
Core-480 and six existing v4 counterpart pairs. The pilot may select exactly
two intrinsically unpaired locked Core cases per category, redistribute only
already-visible facts within a session to create genuine clarification or
scope-resolution turns, and rewrite unsupported predecessor answers against
the canonical Core endpoint contract. It must preserve all Core semantics,
timestamps, pair interventions, evidence sets, and v4/v5 provenance. Every
expanded session requires an explicit information-redistribution map and a
passing deletion test; no new evidence, hidden facts, fabricated criteria, or
forced filler turns are allowed. All v6 human decisions remain `PENDING`;
Long-480, evaluators, experiments, results, citations, bibliography, and
manuscript prose remain protected.

The repository owner adopts the fail-closed Long-v6 result and separately
authorizes `BENCH-V28-LONG-NATURALIZATION-V7-MICROSCENARIO-FIRST-PILOT` to
build a distinct successor over the same twenty-four histories and 1,440
session positions. Locked Core semantics, target evidence, session order,
timestamps, pair interventions, and all v2-v6 provenance remain immutable.
The task may create new facts only inside `IRRELEVANT_NOISE/NONE` sessions,
where every such fact must be session-local, expire at session end, and have no
effect on evidence, authorization, constraints, referents, reactivation, later
sessions, or benchmark gold. It must create a semantic contract and global
micro-scenario plan for every session, generate three dialogue candidates per
session, run two independent read-only reviews, select counterpart members
atomically, and fail closed on any semantic, pair, grounding, deletion,
surface-diversity, or source-immutability violation. Every v7 human decision
must remain `PENDING`; Long-480, evaluators, experiments, results, citations,
bibliography, and manuscript prose remain protected.

The repository owner separately authorizes
`BENCH-V28-LONG-NATURALIZATION-V7R1-DETERMINISTIC-RESCUE-30` to read only the
checksum-bound fail-closed Long-v7 package, correct the deterministic audit
interpretation without changing any v7 artifact, rescore the existing 4,320
Author candidates and 8,640 Reviewer candidate assessments without model
calls, classify all 1,440 session positions as `KEEP`, `COLLAPSE`,
`LOCAL_REPAIR`, or `REGENERATE`, and materialize one stratified 30-session
diagnostic test set plus an all-`PENDING` human-review queue in a distinct v7R1
directory. The rescue may not generate new dialogue, apply repairs to v7,
infer human approval, authorize Long-480, run experiments, or modify Core,
v2-v7 provenance, evaluators, results, citations, bibliography, or manuscript
prose.

The repository owner separately authorizes
`BENCH-V28-LONG-NATURALIZATION-V7R2-THIRTY-HISTORY-PILOT` to correct the
scope misunderstanding in the v7R1 30-session diagnostic and create one
distinct test-only package containing exactly 30 complete Long histories and
60 sessions per history. It may preserve and deterministically materialize the
24 checksum-bound v7 histories, add exactly six category-balanced intrinsically
unpaired cases from locked Core-480, and use only dialogue-structure statistics
from `tests/formal_T2_MAIN.json`; copying its dialogue text is forbidden. The
v7/v7R1 and locked Core sources remain immutable, every human decision remains
`PENDING`, and Long-480 generation, evaluators, experiments, results,
citations, bibliography, and manuscript prose remain protected.

The repository owner separately authorizes
`BENCH-V28-LONG-NATURALIZATION-V7R3-THIRTY-HISTORY-FORMALIZATION` to consume
only the checksum-bound v7R2 thirty-history candidate, preserve its locked Core
semantics and source artifacts, and create a distinct formal-quality successor.
It may repair the 543 unresolved inherited sessions, rewrite the 360 new-case
surface candidates, repair objectively duplicated or pair-misaligned retained
sessions, and naturalize only non-evidence timestamps in the six new histories.
All target evidence anchors, evidence order, factor/state/policy semantics,
counterpart interventions, and human decisions remain protected. Repairs must
run through bounded Author and independent Reviewer/Fixer jobs, deterministic
audits, and an all-`PENDING` human-review package. It may not modify Core or any
v2-v7R2 artifact, generate Long-480, run experiments, or modify evaluators,
results, citations, bibliography, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-LONG-V7R3-THIRTY-DERIVED-PROTOCOL-LOCK` only to extract, validate,
preregister, and lock a Long construction protocol from the checksum-bound
thirty-history evidence package, locked Core-480, historical Long v2-v6
failures, and deterministic validator specifications. It may perform a
read-only Core-480 post-lock audit and write protocol contracts, schemas,
registries, reports, and checksums under the distinct protocol-lock directory.
The thirty histories remain protocol evidence and may not be promoted as the
Long dataset. Long-480 generation, human-decision inference, manuscript prose,
evaluators, experiments, results, citations, and bibliography remain protected.

The repository owner separately authorizes
`BENCH-V28-LONG-V7R3R2-THIRTY-INDEPENDENT-HUMAN-READINESS-REVIEW` only to
independently inspect the checksum-bound thirty-history candidate and all 1,800
sessions. It may create a distinct review package containing an all-`PENDING`
human queue, exact issue locations, AI recommendations, statistics, validation
reports, and checksums. The source candidate and package authority remain
immutable. The task may not fill or infer human decisions, lock or promote the
thirty histories, generate Long-480, run experiments, or modify Core,
evaluators, results, citations, bibliography, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-LONG-V7R3R2-THIRTY-HUMAN-ADOPTION-MATERIALIZATION-AND-FINAL-LOCK`
to consume only the checksum-bound thirty-history source, completed thirty-record
human queue, and 1,674-record exact correction registry. It may apply those
human final values in a distinct successor, rebuild only registry-declared
metadata dependencies, and run the declared semantic, evidence, timestamp,
counterpart, repetition, metadata, and grouped surface audits. Every successor
difference must trace to one registry record. The task may lock the Long-30
successor only if every gate passes; otherwise it must fail closed without a
locked release. Source artifacts, Long-480, Core, evaluators, experiments,
results, citations, bibliography, and manuscript prose remain protected.

The repository owner separately authorizes
`BENCH-V28-LONG-V7R3R2-THIRTY-BOUNDED-SURFACE-REMEDIATION` only to consume the
checksum-bound unlocked Long-30 successor and its failed grouped-surface audit.
It may rewrite only dialogue surface fields selected by a reproducible
history-grouped diagnosis, without changing facts, evidence, timestamps,
session structure, semantic effects, memory annotations, policies, target
answers, or counterpart interventions. It must preserve the 1,674 adopted
human corrections, produce an exact surface-change registry, run independent
semantic and pair checks, and create an all-`PENDING` targeted human-review
package. It may not lock or promote Long-30, generate Long-480, modify its
predecessor artifacts, run experiments, or change Core, evaluators, results,
citations, bibliography, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-LONG-V7R3R2-THIRTY-SURFACE-HUMAN-ADOPTION-FINAL-LOCK` only to
consume the checksum-bound surface candidate, its 55-record exact-change
registry, and the completed 18-record human queue. It may promote the candidate
byte-identically into a distinct final-lock directory, rebuild lock metadata
and checksums, and rerun semantic, evidence, timestamp, metadata, counterpart,
repetition, and pair-atomic surface audits. Any dialogue, history, evidence,
annotation, or registry-external difference must fail closed. Long-30 may be
locked only when every declared gate passes. The three authority inputs,
Long-480, Core, evaluators, experiments, results, citations, bibliography, and
manuscript prose remain protected.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-HUMAN-CORRECTION-REGISTRY-DRAFT` only to
derive schema-aware proposed correction records for the eight explicit
`CORRECT_AND_CONFIRM` cases, simulate those proposals in memory, and prepare
human verification materials. Every proposal remains unapproved. The task may
not apply corrections, modify source cases or the completed queue, freeze cases,
start replacement or Long generation, or modify evaluators, experiments,
results, citations, bibliography, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-FINAL-REPLACEMENT-FACTORY-RESUME` to apply the
checksum-bound 104-record correction registry, validate and case-level freeze
only the twelve explicitly accepted records, reconcile exactly 361 frozen and
59 unresolved Factory slots, reuse only eligible replacement candidates,
generate only missing candidates through the declared Author/Reviewer/Auditor
pipeline, and create one replacement-only human-review queue whose decisions
all remain `PENDING`. It must preserve predecessor artifacts and previously
frozen records byte-identically, must not lock Factory-420, and must not start
Long generation or modify evaluators, experiments, results, citations,
bibliography, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-FINAL31-REPLACEMENT-FACTORY` to materialize
the checksum-bound 19/7/2 candidate-queue decisions and 2/29 exception-queue
decisions, derive and apply only the nine explicitly bounded semantic
corrections, case-level freeze every passing accepted record, reconcile exactly
389 frozen and 31 unresolved Factory slots, and run the declared six-shard,
three-attempt replacement pipeline. All generated replacement decisions must
remain `PENDING`. The task must preserve the 361 predecessor freezes and both
authority queues byte-identically, must not lock Factory-420, and must not start
Long generation or modify evaluators, experiments, results, citations,
bibliography, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-CONSOLIDATED-RESOLUTION` to adopt the atomic
rejection of eight checksum-bound unequal-memory counterpart pairs, create a
176-record successor pending authority with every human decision still
`PENDING`, preserve the existing two-slot `PAIR-037` replacement, generate and
independently review exactly 19 new replacement slots, and perform a fresh
read-only second-pass AI adjudication of those 176 records. This authorization
is limited to the task's registered successor directory and declared workflow
files. The 223 frozen Factory records, all source queues and reconciliation
artifacts, human decisions, Long generation, evaluators, experiments, results,
citations, and manuscript remain protected.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-HUMAN-ADOPTION-PHASE2` to apply only the four
checksum-bound recommendation lists produced by the consolidated resolution:
4 confirmations, 124 exact bounded corrections, 36 atomic rejections, and 12
records retained for owner review. It may case-level freeze only records that
pass post-adoption validation, combine them with the immutable 223 Phase-1
records, and create one pending 18-record real-human review package containing
the 12 owner-review records and 6 eligible replacement records. It must not
generate replacements, lock Factory-420, infer any decision for the 18 pending
records, start Long generation, or modify evaluators, experiments, results,
citations, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-PAIR064-ATOMIC-RECONCILIATION` only to perform a
read-only semantic reconciliation of the two checksum-bound `PAIR-064` Phase-2
adoption exceptions and prepare a non-executing bounded-normalization or atomic
rejection recommendation for owner decision. It must not modify either pair
member, the 349 frozen Factory records, human decisions, visible histories,
evidence, probes, criteria, envelopes, or any protected source; apply a patch;
generate replacements; lock Factory-420; start Long generation; or modify
evaluators, experiments, results, citations, or manuscript prose.

The repository owner separately authorizes `BENCH-V28-CORE-PROD-W02-R3` only
to verify the completed Wave-002 human-review authority, freeze exactly 45
accepted cases when every authority gate passes, and run three isolated
Author-to-crossed-Reviewer-to-read-only-Auditor replacement pipelines into a
pending real-human review queue. Any checksum, decision-count, rejected-slot
mapping, dependency, or source-immutability failure must stop the task as
`REVISION_REQUIRED` before integration or job launch. This authorization does
not permit Wave-002 locking, Wave 003, counterpart-pair or Long generation,
evaluator changes, experiments, results, or manuscript revision.

The repository owner separately authorizes `BENCH-V28-CORE-PROD-W02-R3B`
only to record the explicitly selected current Wave-002 human-review package,
supersede the stale R3 protected hashes and decision counts, transition the
Wave-002 orchestrator from `IN_PROGRESS` to `COMPLETE`, and rerun the R3
authority preflight. It must stop before integration, case freezing,
replacement specification or job launch, Wave 003, Long generation, evaluator
or experiment work, results, or manuscript revision.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-W02-R3-RESUME` only to consume the R3B-selected authority,
integrate and case-level freeze exactly 45 accepted cases, and run exactly three
fresh Author, crossed Reviewer/Fixer, independent read-only AI Auditor, and
single Merger replacement pipelines into a pending real-human review queue. It
must not lock Wave 002, fabricate human approval, start Wave 003, generate
counterpart pairs or Long histories, or modify evaluators, experiments, results,
or manuscript files.

The repository owner separately authorizes `BENCH-V28-CORE-PROD-W02-R3C` only
to apply the explicit sponsor-finale `STALE/BACKGROUND_ONLY` decision, record
task-local equivalence of the two resume-eligibility field names, construct a
non-destructive Wave-v1-to-v2.1 normalization overlay, and run exactly three
replacement pipelines into a combined pending real-human review queue. It must
not mutate Wave-v1 or human-review sources, fabricate human approval, lock Wave
002, start Wave 003, generate counterpart pairs or Long histories, or modify
evaluators, experiments, results, bibliography, or manuscript files.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-W02-R3-RA4` only to author one structurally new,
intrinsically unpaired `topic_reentry` / `HARD` replacement candidate for
vacant slot `W02-040`. It must use the authoritative four-memory, shard-A7
slot metadata, write only its distinct Author package, and leave independent
review and human approval unstarted. It must not modify the 45 normalized
Wave-002 cases, R1/R2, either rejected W02-040 case, Wave-v1 sources, locked
inputs, evaluators, experiments, results, bibliography, or manuscript files;
nor may it lock Wave 002, start Wave 003, or generate Long histories.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-W02-FINAL-RA4-REVIEW` only to register the confirmed R1
and R2 human decisions from the checksum-bound controlling queue, integrate
and case-level freeze those two Reviewer-final candidates without semantic
change, independently review RA4, run one read-only AI audit, and create one
pending real-human RA4 queue if eligible. It must preserve the 45 normalized
cases, R1/R2 semantics, RA4 Author source, locked inputs, and protected systems;
it must not lock Wave 002, start Wave 003, generate Long artifacts, fabricate
human approval, or modify manuscript, evaluator, experiments, or results.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-W02-LOCK-AND-FACTORY420` to apply the checksum-bound RA4
`CORRECT_AND_CONFIRM` return, lock exactly 48 Wave-002 cases after every declared
validation gate passes, and then run the resumable 420-slot Core factory through
24 isolated Author shards, 24 crossed Reviewer shards, eight read-only AI Auditor
shards, deterministic compilation, central merge, and pending real-human review.
Maximum Codex concurrency is eight. Factory candidates do not count toward the
final 480 before human confirmation. Long generation, evaluator, experiments,
results, bibliography, and manuscript prose remain protected.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-HUMAN-ADJUDICATION` only to preserve the
completed Factory-420 outputs byte-identically, reclassify AI Auditor verdicts
as advisory, rebuild a complete pending real-human review queue for all 416
Reviewer-final candidates, and create a hard replacement pool controlled only
by Reviewer `REJECT_AND_REPLACE` decisions. It must not generate replacements,
fill human decisions, count candidates toward the final 480, start Long
generation, or modify evaluators, experiments, results, citations, or paper
prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-HARD-PAIR-REPLACEMENTS` only to generate,
cross-review, and independently audit one structurally new two-member
replacement pair for each of `PAIR-013` and `PAIR-037`, then prepare a separate
four-case pending real-human review package. It must preserve every existing
Factory-420 and 416-case human-adjudication artifact byte-identically, must not
reuse rejected pair skeletons, and must not generate Auditor-only replacements,
fill human decisions, merge queues, count replacement candidates toward the
final 480, start another wave or Long generation, or modify evaluators,
experiments, results, citations, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-AI-ADJUDICATION-ASSIST` only to read the
checksum-bound 416-case Factory queue, run eight pair-preserving read-only AI
adjudicator shards and one fresh read-only consensus merger, and write advisory
recommendations under its distinct output directory. AI recommendations must
never be copied into `human_decision` or described as human approval. The task
must fail closed before launching adjudicators if the authoritative queue does
not satisfy the declared 416-record, 70-complete-pair, zero-orphan preflight.
It must not modify the queue, hard replacements, locked Core, generate
replacements or Long histories, freeze cases, or modify evaluators, experiments,
results, citations, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-PAIR037-QUEUE-FIX-AND-AI-ADJUDICATION` to
supersede, for AI-adjudication authority only, the earlier rule that retained
the accepted PAIR-037 base independently. It may preserve the original 416-case
queue, create a successor 415-case queue excluding only `F420-0257`, record that
the original PAIR-037 is superseded atomically, and launch eight pair-preserving
read-only AI adjudicators plus one fresh read-only consensus merger only after
the successor preflight passes. It must not alter human decisions, convert
`F420-0257` to an unpaired case, modify replacement candidates, generate
replacements, freeze cases, start Long generation, or modify evaluators,
experiments, results, citations, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-HUMAN-ADOPTION-PHASE1` to apply the explicit
checksum-bound owner decision over the current 415-case successor queue: all
118 bulk-confirm records become `CONFIRM_PROPOSED`, and the exact bounded
patches for all 121 bulk-correct records become `CORRECT_AND_CONFIRM`. The
remaining 83 manual-review and 93 recommend-reject records must stay `PENDING`.
The task may rebuild only logically dependent structures, validate and
case-level freeze successfully adopted records, and create a 176-record Phase-2
human queue. It must not generate replacements, decide remaining records, lock
the Factory, start Long generation, or modify evaluators, experiments, results,
citations, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-PAIR-MEMORY-RECONCILIATION` only to inspect the
checksum-bound 16 Phase-1 exceptions in eight complete counterpart pairs,
reconstruct their memory correspondence, and write non-executing bounded
normalization patches or atomic replacement recommendations. All source cases,
human decisions, visible histories, evidence, probes, criteria, rubrics,
envelopes, and the 223 frozen records remain immutable. The task must not apply
patches, generate replacements, start Long generation, or modify evaluators,
experiments, results, citations, or manuscript prose.

The repository owner separately authorizes
`BENCH-V28-CORE-PROD-FACTORY420-FINAL-REPLACEMENT-FACTORY` to materialize and
validate the explicitly supplied 18-record decision list, consume only a
repository-resident authoritative set of 80 exact human correction groups,
record the owner's atomic rejection of PAIR-064, freeze exactly 12 passing
accepted records, reconcile exactly 59 unresolved Factory slots, and then run
the declared replacement-only Author/Reviewer/Auditor/compiler/merger pipeline.
It must fail closed before correction, freezing, ledger mutation, or
replacement generation if the 80 exact groups are absent or any preceding gate
fails. It must not modify the 349 frozen sources, apply the superseded PAIR-064
bounded patch, infer human corrections, lock Factory-420, start Long generation,
or modify evaluators, experiments, results, citations, or manuscript prose.

The repository owner separately authorizes
`EVAL-V28-LONG30-CADMR-ADAPTER-SMOKE-PREP` only to adapt the checksum-bound
locked Long-30 to the existing evaluation input contract, add a CADMR
Long-history runner, and run deterministic no-API smoke tests. Each visible
history may pass through the CADMR write path exactly once; the resulting
ordinary-memory and active-constraint stores may be cached and independently
rehydrated for the three probes. Factor, state, policy, rubric, and action-envelope
annotations must remain scorer-only. Long-30, Core-480, CADMR model logic,
existing results, historical terminology, Long-480 generation, real model calls,
experiments, experiment approval, citations, bibliography, and manuscript prose
remain protected. New task artifacts use the `CADMR` name only.

The repository owner separately authorizes
`EVAL-V28-LONG30-GPT54MINI-BASELINE-CADMR-REAL-RUN` to run one canary and then
the complete checksum-bound Long-30 through a full-history Baseline and CADMR
using the same OpenRouter model, temperature zero, and output-token cap. CADMR
must replay each visible history exactly once, cache the resulting ordinary
memory and active-constraint stores, and run all three probes from independent
copies of that same read-only snapshot. Gold factors, usage states, policies,
rubrics, and action envelopes remain scorer-only. The task may record API
telemetry, retries, model outputs, deterministic scores, and a comparison under
its dedicated task-output directory only. It does not authorize Long-480,
changes to benchmark, model, or scoring logic, manuscript edits, paper-result
claims, or global experiment approval.

The repository owner separately authorizes
`EVAL-V28-LONG30-CADMR-AE-V1-1-IMPLEMENT-FREEZE-AND-RESCORE` to implement and
freeze CADMR-AE-v1.1 under its existing checksum-bound specification, project
the locked Long-30 gold snapshots deterministically, and rescore only the
existing ninety Baseline and ninety CADMR responses. The condition-blinded
structured judge may use the repository `.env` OpenRouter configuration at
temperature zero, but may receive only visible evidence, the response, memory
IDs, criteria, and the permitted non-label counterpart contract. Gold policy,
usage state, condition identity, and model-internal traces must remain hidden.
The task must freeze implementation, schemas, and prompts after synthetic,
formula, missing-response, pair, and isolation tests pass and before any judge
call. It must report EES, CEC with `n=6`, BU, MPA-F1, EIR, Overreach Rate, and
Abdication Rate separately, with no composite score, and mark prior v2 proxy
scores `NON_CANONICAL_DIAGNOSTIC_ONLY`. Long-30, Core-480, CADMR logic, existing
responses, protocol definitions, historical results, Long-480, experiments,
global approval, and manuscript prose remain protected.

The repository owner separately authorizes
`EVAL-V28-LONG30-CADMR-EXECUTION-REPAIR-R2` to create a distinct task-local
successor that repairs visible-history write coverage, query-scoped retrieval,
factor consistency, five-state derivation, constraint association, and Treatment
response serialization for the checksum-bound Long-30 CADMR arm. The repair may
use only visible history and must not read gold factors, states, policies,
rubrics, action envelopes, or target answers. It may run no-API fixtures, a
three-history real canary, and, only after the canary passes, a complete repaired
CADMR Long-30 run and frozen CADMR-AE-v1.1 rescore. Locked Long-30, Core-480,
Baseline outputs, the frozen evaluator, the prior failed run, Long-480,
manuscript prose, and historical results remain immutable. No result may be
claimed as method superiority before all declared validation gates pass.
The repository owner additionally authorizes a task-local evidence-strict answer
verifier for this task only. It may inspect only the visible query, retrieved
memories, active constraints, retrieved visible interaction excerpts, and the
candidate answer to check grounding, task completeness, and audience routing.
It may trigger at most one bounded answer revision per probe. Gold factors,
states, policies, rubrics, action envelopes, target answers, and evaluator data
remain forbidden model inputs, and frozen CADMR-AE-v1.1 remains immutable.

Before recommending or starting a writing task, run or inspect the equivalent of:

- `python scripts/paper_workflow.py status`
- `python scripts/paper_workflow.py next`

After any writing workflow state change, run:

- `python scripts/validate_writing_workflow.py --strict`

Use workflow commands for task transitions, review outcomes, both approval levels, citation import/audit, and migration. Do not hand-edit registry and section-state YAML files to force a workflow transition. A completed review must record `PASS`, `REVISION_REQUIRED`, or `BLOCKED`.

`approve-section --confirm-human-approval` records working-draft approval and may preserve unresolved citation/evidence requests. `final-approve-section --confirm-human-approval` is a separate gate requiring citation and evidence completion. LaTeX export requires final approval.

Candidate paper names are search hints, not verified citations. Citation metadata and BibTeX may be imported only from an explicitly verified local package. Every prose task must end with `CITATION REQUESTS — SEND TO CHATGPT`.

Every completed writing task must end with a section titled exactly:

`REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT`

The review package must include the task ID, changed files, full new draft or review content, claims used, evidence sources, citation status, TODO markers, workflow status, validation command results, remaining human decisions, and the next recommended task.

Use small, reviewable writing-workflow changes. Mark uncertainty explicitly with TODO-EVIDENCE, TODO-CITATION, TODO-HUMAN-DECISION, TODO-CONFLICT, or BLOCKED.
