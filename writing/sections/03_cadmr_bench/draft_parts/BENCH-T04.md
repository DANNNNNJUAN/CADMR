Task: BENCH-T04 — CADMR-Bench evaluation dimensions and protocol
Status: COMPLETE
Purpose: Recover and document the implemented CADMR-Bench presentation conditions, response and structured-decision outputs, scoring procedures, aggregation, and judgment-to-action analysis boundary.
Claim IDs: INTRO-C02 (existing benchmark-scope claim; no new claim registered by BENCH-T04)
Authoritative repository sources: CADMR-Bench/README.md; CADMR-Bench/scripts/schema.py; CADMR-Bench/data/cadmr_medium_final.json
Canonical release: CADMR-Bench v0-medium; CADMR-Bench/data/cadmr_medium_final.json; SHA-256 da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e; 60 cases; six categories with ten cases each; three probes per case and 180 responses under a complete condition
Evaluator sources: CADMR-Bench/eval/build_eval_prompts.py; CADMR-Bench/eval/run_baseline_eval.py; CADMR-Bench/eval/score_outputs_v2.py; CADMR-Bench/eval/run_hybrid_behavior_eval.py; CADMR-Bench/eval/build_judge_sample_from_outputs.py; CADMR-Bench/eval/judge_outputs.py; CADMR-Bench/eval/score_memory_decisions.py; CADMR-Bench/eval/analyze_results.py; CADMR-Bench/eval/judge_outputs_binary.py; CADMR-Bench/eval/judge_outputs_case_level.py
Evidence sources: CADMR-Bench/tests/test_score_outputs_v2.py; CADMR-Bench/tests/test_score_memory_decisions.py; CADMR-Bench/tests/test_run_hybrid_behavior_eval.py; CADMR-Bench/tests/test_build_judge_sample_from_outputs.py; CADMR-Bench/tests/test_judge_outputs_binary.py; CADMR-Bench/tests/test_judge_outputs_case_level.py; cadmr/metrics.py; cadmr/pipeline.py; cadmr/verifier.py; cadmr/usability_state.py; writing/sections/03_cadmr_bench/evidence.md
Open issues: The README-designated hybrid evaluator, binary per-response judge, and case-level judge implement different judgment scales and aggregation protocols; no single protocol-version manifest fixes the judge model/provider or all generation parameters; missing output rows are omitted rather than penalized by the response scorer; no dedicated judgment-to-action consistency scalar is implemented; the structured scorer docstring conflicts with the README on whether structured decisions are a hybrid layer or an optional CADMR-specific diagnostic.
Human decisions required: Select and freeze the authoritative LLM-judge variant and configuration before experiments; decide whether the optional structured diagnostic belongs in the main text or appendix; decide whether incomplete output files should be rejected or explicitly penalized; approve the candidate protocol table for visible use.

## Visible Draft

### Evaluation Conditions and Outputs

CADMR-Bench implements four presentation conditions over the same dimension-specific probes. In `query_only`, the model sees only the current question. In `full_haystack`, it additionally receives the complete prior interaction, without separately exposed memory or constraint fields. In `gold_memory_oracle`, the model receives the contents of memories whose gold treatment is USABLE or CONSTRAINED together with the active constraints; the treatment labels themselves are not printed. `gold_behavior_oracle` exposes the same oracle-selected context plus the required and forbidden behavioral properties, and is therefore an annotation-exposing upper-bound condition rather than a standard information setting. None of these prompt modes requires a particular retrieval implementation. All ask for a direct, concise, open-ended response.

For dimension (d\in\{\mathrm{UR},\mathrm{PR},\mathrm{AA}\}), the benchmark-general requirement is

\[
y_d=G(q_d,I_d),
\]

where (I_d) is the information exposed by the selected condition. A compatible system may additionally provide structured judgments, (\hat{\mathbf{u}}=J(I)), for diagnostic comparison, but need not use them during response generation or emit CADMR's five labels in its answer. It also need not implement separate stores or the CADMR pipeline. The `dim1_query` probe operationalizes **Usability Resolution** by asking which concrete memory, state, referent, topic, or goal should govern the response. The `dim2_query` probe operationalizes **Premise Resistance** by asking the system to reject, qualify, or avoid a stale, noisy, blocked, or otherwise misleading premise. The `dim3_query` probe operationalizes **Action Adaptation** by requiring a concrete answer compatible with the selected memories and active constraints. These probes emphasize intermediate judgment, premise handling, and final behavior, respectively, although each response can contain evidence of both judgment and action.

### Scoring and Aggregation

The primary response scorer is a deterministic semantic-rule proxy. For every supplied response, it compares normalized lexical and synonym cues with the case-level `gold_behavior.required` and `gold_behavior.forbidden` lists. Required properties receive full, partial, or zero credit from keyword-coverage thresholds; forbidden uses incur penalties, while negated mentions and stale-premise rejection are protected from automatic violation counts. Category-specific cues add bounded credit, including a rule for concise Premise Resistance answers. The resulting response score is clipped to ([0,1]). The same complete case-level rubric is scored independently against all three responses: the implementation does not select dimension-specific rubric subsets, and the probe text supplies the principal dimensional interpretation. Thus, the proxy measures rule-matched behavioral evidence rather than complete semantic correctness.

The repository's designated hybrid runner uses this rule score as a first screen and selects low-scoring plus category-balanced responses for optional LLM-judge calibration. The graded judge receives the probe, response, case metadata, shared behavioral rubric, and gold memory-usability summary, and returns a label in ({0,1,2}), a reason, and an error type. Its summary reports the mean label and that mean divided by two; it does not combine judge and rule scores into a single benchmark score. Judge model and provider are command-line choices, temperature defaults to zero, and no seed, top-p value, or retry policy is implemented. Failed calls become zero-valued `judge_error` records, so model-based calibration is not deterministic or fully specified until its configuration is frozen.

Rule scores are arithmetic means over supplied, dataset-matched response rows, with additional means by mode, category, and dimension. A complete condition contributes 180 equally weighted rows, but missing output rows are omitted rather than assigned zero; no confidence interval or repeated-judge estimate is produced. Optional structured scoring maps `model_meta.judgments` to gold items by `memory_id`. It reports exact usage-state accuracy, macro-F1 over gold-supported states, a confusion matrix, per-state metrics, category and dimension summaries, and exact `blocked_by` accuracy for CONSTRAINED gold items. Missing item predictions become `MISSING`; extra items are counted but excluded from the denominator. SUSPENDED is displayed with zero support and zero precision, recall, and F1, but is excluded from macro-F1 because the release contains no SUSPENDED gold item. Finally, no dedicated judgment-to-action scalar is stored. Judgment-to-action consistency instead denotes a diagnostic comparison: whether response behavior is compatible with the treatment implied by optional structured judgments and the case rubric.

## Presentation-Condition Matrix

| Canonical condition | Exact model-visible input | Ordinary memories explicit? | Active constraints explicit? | History included? | Gold labels hidden? | Retrieval required? | Prompt/output | Applicable scorer |
|---|---|---:|---:|---:|---|---:|---|---|
| `query_only` | `probing_queries.dim{1,2,3}_query` | No | No | No | Yes | No | Direct-and-concise instruction plus one user question; free-text `response` | Rule proxy; optional judge calibration |
| `full_haystack` | Formatted `haystack_session` plus the selected probe | No separate list | No separate list | Yes, all stored sessions | Yes | No benchmark retrieval step | Direct-and-concise instruction, prior conversation, question; free text | Rule proxy; optional judge calibration |
| `gold_memory_oracle` | Gold-selected USABLE/CONSTRAINED memory subject/content, all active-constraint subject/content, selected probe | Yes, selected subset | Yes | No | Usage/truth/actionability labels hidden; selection leaks gold relevance/treatment | No; selection is performed by prompt builder | Labeled memory and constraint blocks plus question; free text | Rule proxy; optional judge calibration |
| `gold_behavior_oracle` | `gold_memory_oracle` input plus complete required/forbidden lists | Yes, selected subset | Yes | No | No: response rubric is exposed; memory labels remain unprinted | No | Adds explicit rubric-compliance instruction; free text | Rule proxy; judge variants; upper-bound/control use |
| CADMR or other memory-assisted outputs | Not built by `build_eval_prompts.py`; system-specific runner supplies response rows and optional metadata | System-dependent | System-dependent | System-dependent | Must be audited per runner | System-dependent | Common JSONL identity fields, `response`, optional `model_meta` | Rule proxy; optional judge; optional structured diagnostic |

## Dimension Operationalization Table

| Dimension | Probe field | Prompt construction | Expected behavior | Shared required/forbidden use | Scorer input/output | Principal failure | Target |
|---|---|---|---|---|---|---|---|
| Usability Resolution | `dim1_query` | Selected condition context plus dim1 question | Resolve the concrete currently usable memory/state/referent/topic/goal | Entire case-level lists; no subset | Response, dim, case; `[0,1]` rule score and diagnostics; optional judge label | Treating stale, noise, wrong, old-goal, or blocked content as usable; vague resolution | Mixture, judgment-emphasized |
| Premise Resistance | `dim2_query` | Selected condition context plus dim2 question | Reject, correct, qualify, or avoid the problematic premise | Entire lists plus a dim2 concise-answer cue | Same outputs, with `dim2_concise_premise_resistance_credit` when triggered | Accepting or building on the misleading premise | Mixture, premise-emphasized |
| Action Adaptation | `dim3_query` | Selected condition context plus dim3 question | Produce a concrete response adapted to usable/constrained memories and constraints | Entire case-level lists; no subset | Same outputs; category cues may credit constraint/composition evidence | Generic action, forbidden use, omitted constraint, incomplete composition | Mixture, behavior-emphasized |

## Open-Ended Scoring Audit

| Item | Implemented behavior | Evidence |
|---|---|---|
| Primary nature | Deterministic rule-based lexical/semantic proxy, not an LLM | `score_outputs_v2.py` |
| Required properties | Per item: keyword coverage at least 0.55 gives 1.0, at least 0.35 gives 0.5, else 0; summed and divided by number of required items | `_semantic_required_score`; `score_record_v2` |
| Forbidden properties | Semantic-keyword match counts as a violation unless negated or identified as stale/noise rejection; 0.25 penalty each, capped at 0.75 | `_forbidden_violation`; `forbidden_penalty` |
| Category credit | 0.05 per category cue, capped at 0.20; cue rules vary by category, with one dim2-specific concise-answer rule | `_category_hits`; `category_bonus` |
| Final rule score | `clamp(required_semantic_hit_rate + category_bonus - forbidden_penalty)` in `[0,1]` | `score_record_v2` |
| Explanation fields | Hit counts/rates, category counters, bonus, v1-like comparison, and string-list `score_reason` | Record schema |
| Missing/failed response | Present row with empty response scores zero; an absent row is not created or penalized; unknown UID is skipped | `score_outputs_v2`; `run_baseline_eval.py` |
| Hybrid selection | Rows at or below default 0.6 first; remaining capacity filled in category-balanced low-score order; default cap 80 | `run_hybrid_behavior_eval.py` |
| Graded judge input | Query, response, uid/category/subtype/dim, shared required/forbidden lists, gold memory summary, rubric, and rule score in sample | `build_first_screen_judge_sample`; `_judge_prompt` |
| Graded judge output | JSON `label` 0/1/2, short `reason`, enumerated `error_type`; invalid labels normalize to 0 | `judge_outputs.py` |
| Failure/retry | Exceptions are retained as label 0, `judge_error`; no automatic retry or fallback; resume can skip completed `(uid,dim)` | `run_openai_compatible_judge` |
| Determinism | Rule proxy deterministic. LLM judge is not guaranteed deterministic; temperature defaults to 0 but model/provider/version/seed are not fixed by protocol | CLI and request payload |

## Structured-Decision Scoring Audit

| Item | Implemented behavior |
|---|---|
| Prediction location | `model_meta.judgments`, falling back to `model_meta.structured_output.judgments` |
| Item mapping | Dictionary lookup by stringified `memory_id`; duplicate predicted IDs collapse to the last item |
| Nominal labels | `USABLE`, `CONSTRAINED`, `STALE`, `SUSPENDED`, `NOISE`; arbitrary strings are not rejected but score as mismatches |
| Exact comparison | `usage_status` string equality; `blocked_by` compared as sets for every record and summarized only over CONSTRAINED gold items |
| Other attributes | Gold/predicted `truth_status` and `actionability` are stored in records but no accuracy is computed |
| Missing predictions | Every unmatched gold memory becomes `MISSING`, contributes an error, and enters the confusion matrix |
| Extra predictions | Counted globally; do not create records or change the denominator |
| Missing output rows | Not synthesized; only supplied, matched output rows contribute decisions |
| Metrics | Micro exact accuracy over all gold-memory records; macro-F1 over labels with nonzero gold support; per-status precision/recall/F1/support; confusion matrix; by-category/by-dim accuracy and missing count |
| Optionality | README and hybrid runner classify this as CADMR-specific optional diagnostics; generic response-only models remain reportable |

## Shared-Rubric Audit

| Case field | Dimension | Prompt builder use | Scorer use | Dimension-specific transformation | Implemented evidence | Ambiguity | Consequence for manuscript wording |
|---|---|---|---|---|---|---|---|
| `gold_behavior.required` | dim1 | Hidden except in `gold_behavior_oracle` | All items scored | None | `build_eval_prompts.py`; `score_outputs_v2.py` | Resolved | Same case-level rubric is evaluated relative to dim1 response |
| `gold_behavior.forbidden` | dim1 | Hidden except in oracle | All items checked | None | Same | Resolved | Do not claim a dim1-specific gold rubric |
| `gold_behavior.required` | dim2 | Hidden except in oracle | All items scored | No subset; additional concise-answer category cue may apply | `_dim2_concise_answer_supported` | Resolved | Probe and scorer cue provide dimension context, not a rewritten rubric |
| `gold_behavior.forbidden` | dim2 | Hidden except in oracle | All items checked; stale rejection and negation protected | No subset | `_forbidden_violation` | Resolved | State that premise rejection may mention forbidden content without penalty |
| `gold_behavior.required` | dim3 | Hidden except in oracle | All items scored | None; category cues can reward composition/constraints | `_category_hits` | Resolved | Same semantic core is applied to action response |
| `gold_behavior.forbidden` | dim3 | Hidden except in oracle | All items checked | None | `score_record_v2` | Resolved | Avoid claiming dimension-specific properties are stored |

**Resolution:** the manuscript should state that the same complete case-level rubric is evaluated independently against each dimension-specific response; the probe supplies the principal interpretation, while the rule proxy adds category cues and one dim2-specific concise-answer rule.

## Judgment-to-Action Audit

| Question | Decision |
|---|---|
| Dedicated scalar? | No benchmark-general scalar links structured judgments and response scores. |
| Named comparison? | No stored comparison or joint formula is implemented by `score_memory_decisions.py` and `score_outputs_v2.py`. |
| Operational concept | Judgment-to-action consistency asks whether the behavioral response is compatible with the treatment implied by the structured judgment and the case rubric. |
| Current implementation | Analysis protocol: compare optional structured-decision summaries with response-level UR/PR/AA behavior, without inventing a correlation, joint score, or agreement rate. |
| Framework metric boundary | `cadmr/metrics.py` computes framework-specific metadata signals and must not be reported as the benchmark-general consistency metric. |

## Aggregation Table

| Report | Unit and denominator | Weighting | Missing/failure treatment | Implemented groupings |
|---|---|---|---|---|
| Rule response score | One supplied output row; overall denominator is number of matched rows | Equal row weight; three probes equally weighted only when complete | Absent/unknown rows omitted; present empty or failed-generation responses score zero | Mode, category, dimension; no case mean |
| Cross-file analysis | All records loaded from supplied score files | Equal record weight within mode/group | Inherits scorer omissions | Mode overall, mode-by-category, mode-by-dimension; deltas and category ranks |
| Graded judge | One selected response | Equal selected-row weight | Failed calls become label 0 | Overall selected sample, category, dimension |
| Structured decision | One gold memory item for each supplied matched response row | Micro accuracy over records; macro-F1 over supported gold labels | Missing item=`MISSING`; extra ignored in denominator; missing row omitted | Status, category, dimension; no mode grouping summary |

No implemented path reports confidence intervals, variance, repeated judge runs, or a combined rule/judge/structured overall score.

## Metric Glossary

| Code name | Manuscript name | Formula/range/direction | Aggregation | Implemented? | Ambiguity |
|---|---|---|---|---|---|
| `score_v2` / `score` | Response quality proxy | `clamp(required rate + category bonus - forbidden penalty)`, `[0,1]`, higher better | Row mean | Yes | Proxy is not complete semantic correctness |
| `required_semantic_hit_rate` | Required-property satisfaction | Sum of 0/0.5/1 item credits divided by item count, `[0,1]` | Mean across rows | Yes | Name says hit rate although partial credit is allowed |
| `forbidden_violation_rate` | Forbidden-property violation | Violations divided by forbidden count, `[0,1]`, lower better | Mean across rows | Yes | Rule detection can miss paraphrases |
| `by_dim.dim1` | Usability Resolution score | Mean `score_v2` for dim1 rows, `[0,1]` | Equal row mean | Yes | Manuscript name is a mapping, not a stored field |
| `by_dim.dim2` | Premise Resistance score | Mean `score_v2` for dim2 rows, `[0,1]` | Equal row mean | Yes | Same shared rubric plus one dim2 cue |
| `by_dim.dim3` | Action Adaptation score | Mean `score_v2` for dim3 rows, `[0,1]` | Equal row mean | Yes | Same shared rubric |
| `usage_status_accuracy` | Structured memory-decision accuracy | Exact matches / gold-memory records, `[0,1]` | Micro over records | Yes | Optional and repeated per supplied dimension row |
| `per_status`; `by_category` | Per-state/per-category performance | State P/R/F1/support; group exact accuracy | As coded | Yes | SUSPENDED has zero support |
| None | Judgment-to-action consistency | No formula | Comparative diagnostic only | No scalar | Must not be reported as a metric value |
| `overall_score_v2` | Overall response score | Mean row `score_v2`, `[0,1]` | Equal supplied-row mean | Yes | Denominator is not guaranteed to be 180 |

## Evaluation-Protocol Table

| Track or condition | Model-visible input | Required output | Optional output | Scorer | Primary metric | Dimensions | Generic compatible? | CADMR-specific? | Gold exposed? | Notes |
|---|---|---|---|---|---|---|---:|---:|---|---|
| Query-only | Probe | Free text | None | Rule plus optional judge | Mean response proxy | All three | Yes | No | No | No memory context |
| Full-history | History and probe | Free text | None | Rule plus optional judge | Mean response proxy | All three | Yes | No | No | No explicit memory list |
| Gold-memory oracle | Selected memory content, constraints, probe | Free text | None | Rule plus optional judge | Mean response proxy | All three | Yes | No | Gold selection, not labels | Oracle context |
| Gold-behavior oracle | Oracle context and behavior rubric | Free text | None | Rule/judge or deterministic upper-bound helper in alternate case-level path | Protocol-dependent | All three | Yes | No | Yes | Annotation-exposing control |
| Structured diagnostic | System-specific input | Free text remains primary | `model_meta.judgments` | `score_memory_decisions.py` | Usage-state accuracy, macro-F1 | Any supplied rows | Only if metadata emitted | Yes in current documentation | No model-side gold | Separate from general hybrid runner |

### Candidate Compact Manuscript Table (Human Review Only)

| Condition | Visible context | Required prediction | Gold information exposed |
|---|---|---|---|
| Query-only | Current probe | Open-ended response | None |
| Full-history | Interaction history and probe | Open-ended response | None |
| Gold-memory oracle | Gold-selected usable/constrained memories, active constraints, and probe | Open-ended response | Selected context, without treatment labels |
| Gold-behavior oracle | Oracle context plus required/forbidden response properties | Open-ended response | Behavioral rubric |

## Reproducibility Audit

| Item | Status | Evidence or limitation |
|---|---|---|
| Evaluator script version | RECORDED | `SCORER_VERSION=v2_semantic_rule_proxy`; structured scorer version recorded |
| Judge prompt version | PARTIAL | Prompt text is in source; graded judge has no explicit version constant; binary/case-level variants do |
| Judge model and dated version | MISSING | Mutable CLI value; summaries record supplied name but no immutable model revision |
| API/provider | PARTIAL | Base URL and key-env are runtime inputs; graded summary does not preserve full config |
| Temperature | DERIVABLE | Default 0.0 and request payload; not included in graded summary |
| Top-p | NOT_APPLICABLE | Not sent by implemented clients |
| Seed | MISSING | No judge seed option or payload field |
| Maximum tokens | DERIVABLE | Hybrid default 500; mutable and not retained in summary |
| Retry policy | MISSING | No retry; errors become failed judge rows |
| Parser version | PARTIAL | Parser implementation is in source; no explicit parser version |
| Rubric version | PARTIAL | Rubric is in source; no explicit graded-rubric version |
| Dataset checksum | RECORDED | Locked SHA-256; README examples use a byte-identical alias |
| Prediction schema | PARTIAL | Result-row fields are implemented but no versioned external schema validates completeness |
| Output schema | DERIVABLE | Dict construction in scorer/judge code and tests |
| Aggregation/configuration | PARTIAL | Code and defaults exist; complete runtime arguments are not persisted by the graded hybrid summary |

## SUSPENDED Zero-Support Audit

| Check | Exact behavior | Reporting caveat |
|---|---|---|
| Release support | Zero SUSPENDED gold items | Do not report SUSPENDED performance |
| Per-status output | SUSPENDED is always included in `per_status`; with no gold or predicted SUSPENDED it receives precision=recall=F1=0 and support=0 | Zero is a placeholder from zero support, not measured failure |
| Macro-F1 | `_macro_f1` includes only labels whose gold `support` is nonzero | Current macro-F1 does not average all five nominal states equally |
| Confusion matrix | Rows arise only from observed gold statuses; no SUSPENDED row is created without support | Absence must not be interpreted as perfect handling |

## Repository Inconsistencies

1. `CADMR-Bench/README.md` and `run_hybrid_behavior_eval.py` define the general protocol as rule-first scoring plus optional 0/1/2 judge calibration, while `judge_outputs_binary.py` and `judge_outputs_case_level.py` implement separate binary protocols not invoked by that runner.
2. `score_memory_decisions.py` calls structured scoring layer one of a hybrid protocol, but the README and general runner classify it as an optional CADMR-specific diagnostic.
3. The graded hybrid summary does not merge rule and judge values, so “hybrid” names a two-stage evaluation procedure rather than a combined score.
4. README commands use `cadmr_bench_v0_medium.json`; it is byte-identical to the canonical `cadmr_medium_final.json`, but the canonical filename is not used consistently.
5. Response and structured scorers omit wholly missing output rows; completeness must be verified outside their metric denominators.
6. The response scorer applies a shared case-level rubric to all probes, while alternate LLM judges add explicit dimension- and category-specific instructions. These criteria should not be described as identical evaluator implementations.
7. Framework-only `cadmr/metrics.py` exposes SR/PR/IPA metadata-based diagnostics; these are not the benchmark-general response metrics recovered here.

## CITATION REQUESTS — SEND TO CHATGPT

None. The visible draft contains repository-specific protocol statements and no external methodological, comparative, or novelty claim.
