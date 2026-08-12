Task: BENCH-T05 — CADMR-Bench quality control and leakage checks
Status: COMPLETE
Purpose: Audit structural integrity, annotation consistency, duplication, template reuse, leakage, probe distinctness, shared-rubric adequacy, coverage, and manual-review provenance for the locked CADMR-Bench v0-medium release without modifying it.
Claim IDs: INTRO-C02 (existing benchmark-scope claim; no new claim registered by BENCH-T05)
Canonical release: CADMR-Bench v0-medium; CADMR-Bench/data/cadmr_medium_final.json; 60 cases; six categories; three probes per case; 140 memory annotations
Source checksum: SHA-256 da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e
Authoritative repository sources: CADMR-Bench/README.md; CADMR-Bench/data/cadmr_medium_final.json; CADMR-Bench/scripts/schema.py; CADMR-Bench/scripts/skeletons.py; CADMR-Bench/scripts/build_from_skeletons.py; CADMR-Bench/scripts/build_final_bench.py; CADMR-Bench/scripts/naturalize_surfaces.py; CADMR-Bench/scripts/quality_gate.py; CADMR-Bench/eval/build_eval_prompts.py; CADMR-Bench/eval/score_outputs_v2.py
Audit artifacts: writing/sections/03_cadmr_bench/audits/release_integrity_audit.md; annotation_consistency_audit.md; duplicate_and_similarity_audit.md; leakage_audit.md; probe_and_rubric_audit.md; coverage_audit.md; human_review_checklist.md
Evidence sources: CADMR-Bench/reports/cadmr_medium_final_report.json; CADMR-Bench/reports/cadmr_medium_quality_report.json; CADMR-Bench/reports/cadmr_bench_v0_medium_manifest.json; CADMR-Bench/reports/cadmr_bench_v0_medium_quality_report.json; CADMR-Bench/reports/cadmr_bench_v0_medium_known_issues.md; CADMR-Bench/tests/test_quality_gate.py; CADMR-Bench/tests/test_build_final_bench.py; CADMR-Bench/tests/test_build_from_skeletons.py; CADMR-Bench/tests/test_naturalize_surfaces.py; CADMR-Bench/tests/test_skeletons.py
Open issues: Formal experiments are blocked by systematic probe/shared-rubric mismatch, absence of a concrete misleading premise in all dim2 probes, 24 high-similarity same-skeleton pairs covering 48 cases, and full-history omission of gold-required task details in all ten topic_reentry cases; all 60 cases still require recorded human semantic review; indirect category-template cues remain in every case.
Human decisions required: Decide whether to revise and re-freeze the release or define a new release; approve dimension-specific rubrics or an alternative scoring protocol; decide how to reconstruct premise-bearing dim2 probes; require a semantic deduplication threshold and split policy; assign reviewers for the 60-case checklist; freeze the evaluator and missing-output policy identified by BENCH-T04.

## Visible Draft

### Automated Quality and Leakage Checks

We audited the locked CADMR-Bench v0-medium artifact rather than rebuilding or repairing it. Its SHA-256 checksum matches the release manifest, and the artifact contains 60 unique cases, ten in each of six categories, with three probes per case and 140 memory-treatment annotations. Schema validation and an independent structural audit found no missing required fields, invalid enums, duplicate case or within-case memory/constraint identifiers, incomplete probes, invalid `blocked_by` references, empty required values, unexpected top-level fields, or malformed session-role ordering. Re-running the deterministic quality gate produced no schema error, hard failure, or warning. These checks establish structural compliance with the implemented schema and gate, but they do not establish semantic correctness.

The standard `query_only` and `full_haystack` prompts do not directly expose category or subtype names, usage-state labels, memory or constraint identifiers, annotation fields, skeleton identifiers, or serialized behavioral rubrics. `gold_memory_oracle` intentionally exposes gold-selected memory content and active constraints without treatment labels, whereas `gold_behavior_oracle` also exposes required and forbidden properties and is therefore an annotation-exposing upper-bound condition. Nevertheless, all cases use category-specific probe frames that reveal the expected reasoning pattern. Exact normalization found no completely identical case or history, but 22 duplicated probe sets cover 44 cases. Complementary token-Jaccard, character-trigram, and TF-IDF comparisons identified 24 same-skeleton pairs with mean similarity above 0.90, covering 48 cases. The two-case skeleton cap was respected, but it did not ensure semantic diversity.

### Semantic Review Boundaries

The stored status, truth, actionability, and `blocked_by` descriptors are internally compatible under deterministic checks, and all cases instantiate their declared category-level state pattern. This does not amount to full semantic annotation review. In particular, naturalization replaces the detailed main-memory turn in every `topic_reentry` history with a generic task statement while retaining task-specific details in the USABLE memory and required rubric. Consequently, the `full_haystack` condition cannot recover all behavior required by those ten cases.

Probe and rubric review identified a broader evaluation mismatch. None of the 60 Premise Resistance probes presents a concrete misleading premise; instead, dim2 directly asks which note to reject, constraint to observe, or prior direction to demote. Moreover, every shared case-level rubric contains action-specific properties that are not appropriate requirements for concise Usability Resolution or Premise Resistance responses. Applying the full rubric to all three probes can therefore penalize dimension-appropriate answers, and the bounded dim2 concise-answer bonus does not remove this mismatch. The release note documents manual sampling and two surface-language problems, but records neither sample size, selection procedure, reviewer role, corrections, nor complete case review. A 60-case checklist was therefore prepared for later human assessment, with every reviewer decision left pending. SUSPENDED also has zero support. We therefore treat structural checks as passed but classify the release as blocked for formal experiments until probe/rubric alignment, context grounding, semantic duplication, and human review are resolved.

## Release-Integrity Summary

| Audit | Result | Enforcement | Key finding |
|---|---|---|---|
| Checksum and core counts | PASS | Release lock and independent audit | Hash and all requested counts match |
| Schema and references | PASS | Schema plus independent audit | Zero schema, ID, probe, reference, empty-value, or ordering defects |
| Existing quality gate | PASS | Implemented gate, rerun on canonical file | Zero hard failures and warnings |
| Semantic duplication | FAIL | Not enforced by gate | 24 same-skeleton pairs above 0.90 mean similarity; 48 cases involved |
| Probe/rubric fit | FAIL | Not enforced | Systematic dimension mismatch |
| Manual semantic review | INCOMPLETE | Documentary only | Sampling extent and reviewer provenance absent |

## Annotation-Consistency Summary

- All 70 USABLE, 29 CONSTRAINED, 11 STALE, and 30 NOISE records satisfy their stored descriptor conventions; SUSPENDED count is zero.
- All 60 cases pass deterministic category-pattern checks.
- Ten `topic_reentry` cases are PARTIAL because detailed USABLE-memory content required by the rubric is absent from full history.
- Complete case-by-case status is recorded in `annotation_consistency_audit.md`; no label was changed.

## Duplicate and Near-Duplicate Summary

- Complete semantic cases: zero exact duplicate groups after identifier removal and positional ID mapping.
- Complete histories: zero exact duplicate groups.
- Probe sets: 22 exact duplicate groups covering 44 cases.
- Individual probes: 53 duplicate groups covering 156 of 180 probe instances; 77 normalized probe strings are unique.
- Final user queries: 11 duplicate groups covering 56 cases; only 15 normalized values are unique.
- Near duplicates: 24 case pairs exceed 0.90 under the mean of token Jaccard, character-trigram cosine, and TF-IDF cosine; every pair shares a skeleton and category.
- At thresholds 0.70, 0.80, and 0.90, the same 24 pairs are selected; 22 remain at 0.95 and five at 0.99.

## Template-Reuse Summary

- Thirty-six skeletons are used: 24 twice and 12 once; maximum reuse is two.
- Repeated category-specific dim1/dim2 frames and final-user-query frames are systematic.
- The release respects the documented cap but surface variation is insufficient to distinguish 24 paired cases semantically.
- Probe wording can reveal category and expected response form without inspecting memory content.

## Leakage Summary by Presentation Condition

| Condition | Direct labels/IDs | Gold context | Behavioral rubric | Indirect template cues | Classification |
|---|---:|---|---|---|---|
| `query_only` | 0 | No | No | All 60 cases | No direct leakage; systematic category cueing |
| `full_haystack` | 0 | History only | No serialized rubric | All 60 cases | No direct field leakage; two cases naturally repeat one constraint/rubric phrase |
| `gold_memory_oracle` | 0 | Gold-selected memory and constraints | No | All 60 cases | Intended oracle selection |
| `gold_behavior_oracle` | 0 labels/IDs | Gold-selected context | Yes, all rows | All 60 cases | Intended annotation-exposing upper bound |

## Probe-Distinctness Summary

- `DISTINCT`: 0.
- `PARTIALLY_OVERLAPPING`: 60.
- `COLLAPSED`: 0.
- `UNCLEAR`: 0.
- Dim1 consistently asks for resolution and dim3 asks for an adapted action, but dim2 does not instantiate the intended premise-resistance interaction.

## Shared-Rubric Adequacy Summary

- `RUBRIC_ALIGNED`: 0.
- `PARTIAL_ALIGNMENT`: 60.
- `MISALIGNED`: 0 at the individual irrecoverable-case level; the pattern is nevertheless systematic across the release.
- Every rubric includes action-specific required content that is not uniformly meaningful for dim1 and dim2.
- The scorer selects no dimension-specific subset; the dim2 bonus is insufficient to remove full-rubric penalties.

## Distributional Coverage

| Dimension | Coverage |
|---|---|
| Category | Six categories, ten each |
| Subtype | 26; uneven, with `return_after_interruption` and `multi_memory_constraints` each at ten |
| Domain | 15 labels, counts 1–9 |
| Memories/case | 40 cases with two; 20 with three |
| Constraints/case | 30 with zero; 30 with one; all high/hard/current |
| Usage combinations | 19 C+U; 10 C+U+U; 10 N+N+U; 10 N+U; 11 S+U |
| History | 4–6 sessions and 8–12 turns |
| Probe length | 6–17 normalized words; median 11 |
| Rubric | Exactly three required and two forbidden items per case |
| Skeleton reuse | Maximum two |

Category balance is not evidence of real-world representativeness or semantic diversity.

## Manual-Review Provenance

- The known-issues note states that manual sampling found mechanical opening phrasing and one grammar error.
- Sample size, selection method, reviewer identity or role, criteria, representativeness, and applied corrections are not recorded.
- No evidence establishes that every case was reviewed or that annotation agreement was measured.
- The 60-case checklist remains entirely PENDING; automated concerns are included only as reviewer aids.

## Candidate Manuscript Table

| Audit family | Checks | Enforcement | Release result | Remaining limitation |
|---|---|---|---|---|
| Structural integrity | Schema, IDs, probes, references, empties, ordering | Schema/gate plus audit | PASS | Schema does not enforce semantic fit |
| Surface leakage | Labels, IDs, construction text, oracle exposure | Gate plus prompt audit | PASS for direct standard leakage | Category-template cues remain |
| Duplication | Exact and three-view near similarity | Audit only | FAIL | 24 highly similar pairs |
| Annotation/context | State descriptors and history grounding | Audit only | PARTIAL | Ten topic-reentry histories omit required details |
| Probe/rubric | Distinctness, false premise, shared applicability | Audit only | FAIL | Systematic mismatch blocks experiments |
| Human review | Sampling and full checklist provenance | Documentary | INCOMPLETE | All 60 checklist decisions pending |

## Issue Classifications

- BLOCKING: All 60 dim2 probes lack a concrete misleading premise.
- BLOCKING: All 60 shared rubrics are only partially aligned across dimensions.
- BLOCKING: Ten `topic_reentry` full histories omit task details required by gold behavior.
- BLOCKING: Twenty-four high-similarity same-skeleton pairs cover 48 cases.
- MAJOR: Category-specific probe templates reveal the expected reasoning form in every case.
- MAJOR: No complete human semantic-review record exists.
- MINOR: SUSPENDED has zero support; subtypes and domains are uneven; all constraints share high/hard/current descriptors.
- STYLE: Documented grammar and mechanical phrasing remain in the frozen artifact.

## Release Decision

**BLOCKED FOR FORMAL EXPERIMENTS.** Structural and direct-leakage checks pass, but the systematic semantic, duplication, and evaluation-alignment findings meet the task's blocking criteria. BENCH-T05 itself is complete as an audit. The dataset, builders, schemas, evaluators, and results were not modified.

## CITATION REQUESTS — SEND TO CHATGPT

None. BENCH-T05 contains only repository-grounded release-audit statements.
