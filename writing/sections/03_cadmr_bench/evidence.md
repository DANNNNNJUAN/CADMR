# CADMR-Bench Evidence Inventory

## BENCH-T01 Repository Facts

| Evidence ID | Supported statement | Status | Authoritative source paths |
|---|---|---|---|
| BENCH-E01 | A benchmark case stores ordinary memories, active constraints, prior history, three probing queries, per-memory usability annotations, and a response-level behavioral rubric. | VERIFIED | `CADMR-Bench/scripts/schema.py`; `CADMR-Bench/data/cadmr_medium_final.json` |
| BENCH-E02 | CADMR-Bench evaluates Usability Resolution, Premise Resistance, and Action Adaptation. | VERIFIED | `CADMR-Bench/README.md`; `CADMR-Bench/eval/build_eval_prompts.py` |
| BENCH-E03 | The six categories are `stale_memory`, `constrained_memory`, `subject_referent_shift`, `topic_reentry`, `goal_shift`, and `compositional_memory`. | VERIFIED | `CADMR-Bench/README.md`; `CADMR-Bench/scripts/schema.py`; `CADMR-Bench/scripts/skeletons.py` |
| BENCH-E04 | Evaluation presentations include query-only, full-history, and oracle-context modes, so the benchmark does not require a single retrieval mechanism. | VERIFIED | `CADMR-Bench/eval/build_eval_prompts.py` |
| BENCH-E05 | Open-ended responses are evaluated against required and forbidden behavioral properties. | VERIFIED | `CADMR-Bench/scripts/schema.py`; `CADMR-Bench/eval/score_outputs_v2.py` |
| BENCH-E06 | Structured memory judgments can be compared with gold usage labels when a system supplies them, but response-only systems remain evaluable. | VERIFIED WITH DOCUMENTATION CAVEAT | `CADMR-Bench/README.md`; `CADMR-Bench/eval/score_memory_decisions.py` |
| BENCH-E07 | Ordinary memories and active constraints are separate benchmark fields, and framework code also maintains distinct representations. | VERIFIED | `CADMR-Bench/scripts/schema.py`; `cadmr/schemas.py`; `cadmr/stores.py` |
| BENCH-E08 | Relevance, validity, usability, and behavioral adaptation have distinct approved definitions. | VERIFIED | `writing/terminology.yaml`; `cadmr/usability_judge.py`; `cadmr/usability_state.py`; `cadmr/verifier.py` |

## BENCH-T02 Taxonomy Facts

| Evidence ID | Supported statement | Status | Authoritative source paths |
|---|---|---|---|
| BENCH-E09 | The benchmark schema permits five per-memory usage labels: USABLE, CONSTRAINED, SUSPENDED, STALE, and NOISE. | VERIFIED | CADMR-Bench/scripts/schema.py |
| BENCH-E10 | Gold usage labels are stored for every ordinary memory and accompanied by truth status, actionability, blocking constraints, and allowed/forbidden uses. | VERIFIED | CADMR-Bench/scripts/schema.py; CADMR-Bench/data/cadmr_medium_final.json |
| BENCH-E11 | Current scenario builders assign characteristic multi-state patterns by category; one case may contain several states. | VERIFIED | CADMR-Bench/scripts/skeletons.py; CADMR-Bench/scripts/build_from_skeletons.py; final data |
| BENCH-E12 | Categories, usage states, and dimensions are separate structures: categories identify scenario families, states annotate memories, and dimensions identify probes. | VERIFIED | README; schema; skeletons; prompt builder |
| BENCH-E13 | SUSPENDED is allowed by schemas and derived by framework code, but no serialized benchmark case under CADMR-Bench/data currently contains it. | VERIFIED WITH COVERAGE CAVEAT | CADMR-Bench/scripts/schema.py; cadmr/usability_state.py; repository data search |
| BENCH-E14 | Framework factorized attributes are not stored in benchmark cases and are not mandatory generic-system outputs. | VERIFIED | cadmr/schemas.py; cadmr/usability_state.py; benchmark schema; README |
| BENCH-E15 | The current final artifact uses category-specific state patterns, with goal shift varying between constrained and stale treatment of the old goal. | VERIFIED | CADMR-Bench/data/cadmr_medium_final.json |

## BENCH-T03 Construction And Release Facts

| Evidence ID | Supported statement | Status | Authoritative source paths |
|---|---|---|---|
| BENCH-E16 | The paper working release is CADMR-Bench/data/cadmr_medium_final.json, which README names as the final-builder output and standalone quality-gate input. | VERIFIED | CADMR-Bench/README.md |
| BENCH-E17 | The canonical file is byte-identical to the frozen cadmr_bench_v0_medium artifact and matches its manifest checksum. | VERIFIED | Canonical file; v0 file; v0 manifest; byte comparison |
| BENCH-E18 | The locked release contains 60 cases, ten per category, three probes per case, and 140 memory-treatment annotations. | VERIFIED | Canonical file; final report; quality report |
| BENCH-E19 | The canonical construction path uses static skeletons, deterministic case assembly, deterministic naturalization, rule-based acceptance, and JSON serialization. | VERIFIED | skeletons.py; build_from_skeletons.py; naturalize_surfaces.py; build_final_bench.py |
| BENCH-E20 | Stored final reports record zero hard failures, schema errors, duplicate IDs, leakage detections, thin rubrics, or warnings. | VERIFIED | cadmr_medium_final_report.json; cadmr_medium_quality_report.json |
| BENCH-E21 | Model-proposed skeleton candidates and hard-negative construction are implemented as separate branches and are not imported by the canonical final builder. | VERIFIED | generate_skeleton_candidates.py; build_hard_negative_bench.py; build_final_bench.py |
| BENCH-E22 | Manual sampling is documented for the byte-identical frozen artifact, but complete human-review provenance is not recorded. | PARTIAL | cadmr_bench_v0_medium_known_issues.md; v0 manifest |
| BENCH-E23 | SUSPENDED has zero annotations in the canonical release. | VERIFIED | Direct canonical artifact audit |
| BENCH-E24 | formal_T2_MAIN.cadmr_bench.json is a distinct 208-case stale-only external conversion rather than the six-category canonical release. | VERIFIED | Artifact metadata, counts, checksum, and conversion source |

## BENCH-T04 Evaluation Protocol Facts

| Evidence ID | Supported statement | Status | Authoritative source paths |
|---|---|---|---|
| BENCH-E25 | Four prompt-builder conditions are implemented: query_only, full_haystack, gold_memory_oracle, and gold_behavior_oracle. | VERIFIED | CADMR-Bench/eval/build_eval_prompts.py |
| BENCH-E26 | Gold-memory oracle prints only USABLE/CONSTRAINED memory subject/content plus active constraints; gold-behavior oracle additionally exposes the complete response rubric. | VERIFIED | CADMR-Bench/eval/build_eval_prompts.py |
| BENCH-E27 | The v2 response scorer applies the same complete case-level required/forbidden lists independently to each dimension response and does not select dimension-specific subsets. | VERIFIED | CADMR-Bench/eval/score_outputs_v2.py |
| BENCH-E28 | The deterministic rule proxy combines graded required-property keyword coverage, bounded category credit, and bounded forbidden-use penalties into a clipped zero-to-one row score. | VERIFIED | CADMR-Bench/eval/score_outputs_v2.py; tests/test_score_outputs_v2.py |
| BENCH-E29 | The README-designated hybrid runner uses rule scoring as a first screen and optional sampled 0/1/2 LLM-judge calibration, without computing a combined rule-and-judge score. | VERIFIED | CADMR-Bench/README.md; CADMR-Bench/eval/run_hybrid_behavior_eval.py; CADMR-Bench/eval/judge_outputs.py |
| BENCH-E30 | Structured scoring maps optional model_meta judgments to gold annotations by memory_id and reports exact status accuracy, supported-state macro-F1, per-state metrics, confusion, category/dimension summaries, and constrained blocked_by exact accuracy. | VERIFIED | CADMR-Bench/eval/score_memory_decisions.py; CADMR-Bench/tests/test_score_memory_decisions.py |
| BENCH-E31 | Missing predicted memory items are recorded as MISSING and extras are counted outside the denominator, while wholly absent output rows are not synthesized by either scorer. | VERIFIED | CADMR-Bench/eval/score_memory_decisions.py; CADMR-Bench/eval/score_outputs_v2.py |
| BENCH-E32 | No dedicated stored scalar links structured judgments to behavioral responses; current judgment-to-action consistency is a comparative diagnostic boundary. | VERIFIED | CADMR-Bench/eval/score_memory_decisions.py; CADMR-Bench/eval/score_outputs_v2.py; CADMR-Bench/eval/run_hybrid_behavior_eval.py |
| BENCH-E33 | SUSPENDED appears in per-status output with zero support but is excluded from macro-F1 because macro-F1 averages only gold-supported states. | VERIFIED | CADMR-Bench/eval/score_memory_decisions.py; canonical release audit |
| BENCH-E34 | Rule scores are equally averaged over supplied matched rows overall and by mode/category/dimension; no confidence interval, variance, repeated-judge estimate, or per-case response mean is implemented. | VERIFIED | CADMR-Bench/eval/score_outputs_v2.py; CADMR-Bench/eval/analyze_results.py |
| BENCH-E35 | Judge model/provider/version, seed, and complete runtime configuration are not frozen by the general protocol, and failed graded judge calls become zero-valued judge_error records without retry. | VERIFIED | CADMR-Bench/eval/run_hybrid_behavior_eval.py; CADMR-Bench/eval/judge_outputs.py |
| BENCH-E36 | Binary per-response and case-level judge implementations coexist with, but are not invoked by, the README-designated graded hybrid runner. | VERIFIED | CADMR-Bench/eval/judge_outputs_binary.py; CADMR-Bench/eval/judge_outputs_case_level.py; CADMR-Bench/eval/run_hybrid_behavior_eval.py |

## BENCH-T05 Release Quality Audit Facts

| Evidence ID | Supported statement | Status | Authoritative source paths |
|---|---|---|---|
| BENCH-E37 | The canonical checksum and requested case, category, probe, annotation, and state counts match the release lock. | VERIFIED | Canonical artifact; release manifest; release_integrity_audit.md |
| BENCH-E38 | Schema validation and the rerun quality gate report zero schema errors, hard failures, warnings, duplicate case IDs, or direct gate-detected leakage. | VERIFIED | schema.py; quality_gate.py; /tmp rerun; stored final/quality reports |
| BENCH-E39 | Independent structural checks found no duplicate within-case IDs, malformed probe sets, invalid references, empty/null values, unexpected top-level fields, or malformed session ordering. | VERIFIED | release_integrity_audit.md; canonical artifact |
| BENCH-E40 | Twenty-four same-skeleton case pairs exceed 0.90 mean similarity under token Jaccard, character-trigram cosine, and TF-IDF cosine, covering 48 cases. | VERIFIED | duplicate_and_similarity_audit.md; canonical artifact |
| BENCH-E41 | Twenty-two exact normalized probe-set duplicate groups cover 44 cases; only 77 normalized probe strings and 15 normalized final-user-query strings are unique. | VERIFIED | duplicate_and_similarity_audit.md |
| BENCH-E42 | Standard conditions expose no direct category/state labels or IDs, but category-specific probe frames reveal the expected reasoning pattern in every case. | VERIFIED | leakage_audit.md; build_eval_prompts.py; naturalize_surfaces.py |
| BENCH-E43 | All ten topic_reentry histories omit task-specific details retained in the USABLE memory and required behavioral rubric, affecting full-history recoverability. | VERIFIED | annotation_consistency_audit.md; canonical artifact; naturalize_surfaces.py |
| BENCH-E44 | None of the 60 dim2 probes states a concrete misleading premise; all are metalinguistic prompts identifying what to reject, limit, ignore, or combine. | VERIFIED | probe_and_rubric_audit.md; canonical artifact |
| BENCH-E45 | Every case-level shared rubric includes action-specific requirements that are not uniformly applicable to dim1 and dim2, yielding systematic partial alignment. | VERIFIED | probe_and_rubric_audit.md; score_outputs_v2.py |
| BENCH-E46 | Manual sampling is documented only through two surface issues; sample size, selection, reviewer role, criteria, corrections, and complete-review status are absent. | VERIFIED | v0 known-issues note; human_review_checklist.md |
| BENCH-E47 | The release-level decision is BLOCKED FOR FORMAL EXPERIMENTS while the audit task itself is COMPLETE. | VERIFIED | BENCH-T05.md; release_integrity_audit.md; workflow history |

## Result Sources

- TODO-EVIDENCE: no authoritative model-result source is registered. BENCH-T01 through BENCH-T05 make no model-performance claims.

## Dataset Statistics

- BENCH-T03 locks authoritative release counts and checksum. BENCH-T06 remains responsible for integrating approved dataset statistics into the section.

## Missing Evidence

- BENCH-T04 resolved the shared-rubric and core-scoring behavior; evaluator variant selection and configuration freezing remain human decisions before experiments.
- BENCH-T05 blocks formal experiments on the locked release pending probe/rubric realignment, context-grounding repair, semantic deduplication, and recorded human review.
- BENCH-T06 must designate authoritative dataset statistics before any counts appear in manuscript prose.
- The BENCH-T03 working release lock designates cadmr_medium_final.json; final section approval must preserve or explicitly replace this lock.
- The paper must not claim that all five permitted labels are instantiated because SUSPENDED has zero release instances.
- Git commit and benchmark schema version remain unavailable.
- Complete human semantic-review provenance remains undocumented.

## Conflicts And Ambiguities

- The README presents structured memory-decision scoring as an optional CADMR-specific diagnostic; the scorer docstring describes it as one layer of a hybrid protocol.
- Current subject, goal, and state are encoded across multiple fields rather than represented as standalone top-level fields.
- The benchmark and framework use different representations for active-constraint temporal metadata.
- `SUSPENDED` is an allowed usage label, but no dedicated category validator requires it.
- No serialized benchmark case currently instantiates SUSPENDED; its builder wording and framework derivation emphasize different temporary non-use conditions.
- The current open-ended scorer applies one case-level behavioral rubric to all three dimension-specific probes.
- The README uses the canonical final filename for building and quality checks but the byte-identical v0 alias in evaluation examples.
- The final report omits seed and difficulty even though the documented command and case metadata support them.
- The canonical quality gate detects duplicate IDs but does not implement semantic near-duplicate detection.

## Human Decisions

- TODO-HUMAN-DECISION: decide during section review whether the optional structured-decision diagnostic should be presented in the main text or appendix.
- TODO-HUMAN-DECISION: select and freeze the authoritative LLM-judge variant and complete runtime configuration before experiments.
- TODO-HUMAN-DECISION: define whether incomplete output files are rejected or penalized before reporting response aggregates.
- TODO-HUMAN-DECISION: decide whether to revise and re-freeze v0-medium or create a successor release that resolves BENCH-T05 blocking findings.
- TODO-HUMAN-DECISION: assign reviewers and complete the 60-case semantic checklist before release approval.
- TODO-HUMAN-DECISION: decide whether the BENCH-T02 candidate category table belongs in visible prose.
- TODO-HUMAN-DECISION: decide whether the visible manuscript should explicitly state that the current final artifact has no SUSPENDED cases.
- TODO-HUMAN-DECISION: confirm during section review that the BENCH-T03 canonical release lock remains cadmr_medium_final.json.
- TODO-HUMAN-DECISION: decide whether fuller manual-review provenance is required before final approval.
- TODO-HUMAN-DECISION: decide whether to create the candidate pipeline figure.

## BENCH-WRITE-T01R Locked v3 Supersession

The v3 release evidence below supersedes the earlier 60-case working-release gaps
for the current Section 03 draft. Historical entries above remain as provenance and
must not be read as the current release state.

| Evidence ID | Supported statement | Status | Authoritative source paths |
|---|---|---|---|
| BENCH-E48 | The authoritative Section 03 release contains 144 cases, 351 memory annotations, 120 representatives, 24 counterpart additions, 96 unpaired representatives, 48 paired records, and 24 counterpart pairs. | VERIFIED | `CADMR-Bench/releases/cadmr_bench_v27_core_144_release_v3/release_statistics.json`; `release_manifest.yaml` |
| BENCH-E49 | The release has 11 single-state and 133 mixed-state cases, and per-memory policies total 173 EXECUTE, 57 EXECUTE_LIMITED, 19 WITHHOLD, 32 BACKGROUND_ONLY, and 70 IGNORE. | VERIFIED | `release_statistics.json`; generated Section 03 CSV tables |
| BENCH-E50 | Factor annotations cover relevance, validity, temporal status, actionability, and constraint relation; NOT_ASSESSED is a defined non-judgment value rather than an unresolved outcome. | VERIFIED | `cadmr_bench_schema_v1_1.yaml`; `CADMR-Bench/evaluation/protocol/action_envelope_metric_spec_v1_1.yaml` |
| BENCH-E51 | Usage states map deterministically per memory to EXECUTE, EXECUTE_LIMITED, WITHHOLD, BACKGROUND_ONLY, and IGNORE. | VERIFIED | `action_envelope_metric_spec_v1_1.yaml`; `compositional_action_envelope_contract.yaml` |
| BENCH-E52 | The three probe families are elicitation channels for one composite action policy and contain 2,620 required and 1,817 forbidden criteria in total. | VERIFIED | `action_envelope_metric_spec_v1_1.yaml`; `release_statistics.json`; `table_probe_family_distribution.csv` |
| BENCH-E53 | The 24 counterpart pairs contain 15 one-delta and 9 two-dependent-delta pairs, with 24 unaffected policy invariants. | VERIFIED | `release_audit/counterpart_delta_report.json`; `release_statistics.json` |
| BENCH-E54 | All 144 final designs were human-confirmed by one integrated repository-owner review; 130 base proposals were confirmed as proposed, 14 directly corrected, and none rejected. | VERIFIED WITH PUBLIC-PROVENANCE CAVEAT | `release_statistics.json`; frozen v3 review provenance; `table_human_review_summary.csv` |
| BENCH-E55 | The release contains 19 SUSPENDED annotations across 17 cases, meeting the minimum threshold of 18 annotations across five categories and nine trigger families. | VERIFIED | `release_statistics.json`; `release_audit/coverage_report.json`; `table_suspended_coverage.csv` |
| BENCH-E56 | Dev, validation, and hidden test each contain 48 cases, eight per category, eight complete counterpart pairs, 16 paired records, and 32 unpaired records. | VERIFIED | `release_statistics.json`; `release_split_assignments.csv`; `release_audit/split_balance_report.json` |
| BENCH-E57 | Cross-split leakage, hidden-test sealing, and deterministic double-build checks pass; all release checksums verify. | VERIFIED | `release_audit/cross_split_leakage_report.json`; `hidden_test_sealing_report.json`; `deterministic_build_report.json`; `release_checksums.sha256` |
| BENCH-E58 | CADMR-AE-v1.1 specifies EES and CEC as primary, BU, MPA-F1, and EIR as secondary, with overreach, abdication, and pair diagnostics; evaluator implementation remains deferred. | VERIFIED | `CADMR-Bench/evaluation/protocol/action_envelope_metric_spec_v1_1.yaml`; `release_status.yaml` |
