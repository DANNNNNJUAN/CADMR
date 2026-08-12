# CADMR-Bench Canonical-Release Discovery and Lineage Audit

Date: 2026-07-30
Scope: read-only repository audit
Workflow state changed: no
Benchmark data or scientific code changed: no

## Executive Finding

The repository does not contain an artifact that is both named `v18` and contains approximately 480 cases. Every `v18` dataset is a 30-case, five-per-category pretest. The most referenced terminal `v18` artifact is `CADMR-Bench/data/cadmr_bench_v18_llm_surface_insert_hard_polished_directfix_5each.json`; it has 30 cases and was used by the stored `v18` evaluation runs. It is not a release: it has no release ID, schema version, manifest, split metadata, or human approval.

The repository separately contains an 18-path, 17-byte-distinct family of 480-case datasets. The last local filename in that family is `CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json`, but neither it nor any other 480-case artifact is designated canonical by a manifest, release lock, human approval, or paper workflow record. The `v19`-`v26` files are not referenced by stored result summaries. Therefore no canonical 480-case `v18` recommendation is currently supportable.

The label `v18` functions as a filename-level iterative build/pretest label, not as a declared release ID, schema version, or complete 480-case release. Stored reports frequently identify their internal builder versions as `cadmr_bench_v3_llm_surface`, `cadmr_bench_v6_hard_negative`, or `humanized_long_dialogues_v1`, confirming that filename version and schema/builder version are different concepts.

## Actual V18 Candidate Inventory

All five files contain 30 unique cases, six categories with five cases each, exactly three probes per case, 70 ordinary memories, 15 active constraints, and 70 memory-treatment annotations. Their state distribution is USABLE 35, CONSTRAINED 14, STALE 6, NOISE 15, SUSPENDED 0. All use one flat case-level `gold_behavior` rubric; none stores factorized `memory_factors`, split metadata, counterfactual-pair metadata, release metadata, a schema version, or a release manifest.

| Path | Bytes | SHA-256 | Provenance/status |
|---|---:|---|---|
| `CADMR-Bench/data/cadmr_bench_v18_llm_surface_insert_hard_polished_5each.json` | 4,657,350 | `e96b9d576944874dfbafacc4a15fb7eb9db6c1c1871ebe2dc5ce26a2edf05e8e` | Initial surface-polish output; report records `partial: true`, 356 failed chunks, and 807 local topic mismatches; intermediate. |
| `CADMR-Bench/data/cadmr_bench_v18_llm_surface_insert_hard_polished_retry1_5each.json` | 4,531,984 | `43fae7d9cbf1b8d711073adbbfc3679fb41b63a60130b96fb7f30c74ed697ae5` | Surface-polish retry; `partial: true`; intermediate. |
| `CADMR-Bench/data/cadmr_bench_v18_llm_surface_insert_hard_polished_retry2_5each.json` | 4,480,227 | `b0b3b59c201de5724884f9d43390394a02b767b88a83ae02ce6270a59a2bc3a2` | Surface-polish retry; `partial: true`; intermediate. |
| `CADMR-Bench/data/cadmr_bench_v18_llm_surface_insert_hard_polished_retry3_5each.json` | 4,454,641 | `50caaf09b035e156e2b4e8dc01d4619b23574213416c0a2072a85c92f32e2ea8` | Surface-polish retry and directfix input; `partial: true`; intermediate. |
| `CADMR-Bench/data/cadmr_bench_v18_llm_surface_insert_hard_polished_directfix_5each.json` | 4,424,485 | `55089f4bdd7d8495718cf2617e3bc260912a9324bee1ab65965e1815fdc8fbd6` | Deterministic repair of retry3; report records 28 repaired cases, 207 fallback session repairs, 10 query polishes, and zero remaining local topic mismatches. Referenced by 36 stored report/result files. Terminal experimental candidate, but not a release. |

Each `v18` quality report records zero duplicate UIDs, schema errors, hard failures, warnings, prompt leakage, topic-reentry leakage, cross-domain leakage, thin-gold behavior, and generic-gold overuse under the implemented legacy quality gate. These checks do not cover release authority, semantic duplication, dimension-specific rubric fit, factorization, split integrity, or human review.

## All 480-Case Artifacts

The repository contains the following 480-case paths. `v1_long_medium_polished` and `v3...dedup_fixed_polished` are byte-identical, leaving 17 unique byte artifacts across 18 paths.

| Path | Bytes | SHA-256 | Classification |
|---|---:|---|---|
| `CADMR-Bench/data/cadmr_bench_v1_long_medium_polished.json` | 5,376,145 | `309c4c3a269e9398710b00a5a8fb9a13cb0e8052d8e8a71633392a15c43b3304` | Misleading alias of polished v3 data; unclear/nonrelease. |
| `CADMR-Bench/data/cadmr_bench_v3_llm_surface_gpt54mini_80each_dedup.json` | 5,123,951 | `3cf22182f748c2dcf4fe2fdb3ad9554dee4ae85da27e0a7eb2e16182a1833070` | Completed 480-case v3 generation candidate. |
| `CADMR-Bench/data/cadmr_bench_v3_llm_surface_gpt54mini_80each_dedup_fixed.json` | 5,127,727 | `cc153e885ac8864b33f05a523e4f1e66438d907d7753403e2803c703606617fd` | v3 repetition/assistant-detail repair. |
| `CADMR-Bench/data/cadmr_bench_v3_llm_surface_gpt54mini_80each_dedup_fixed_polished.json` | 5,376,145 | `309c4c3a269e9398710b00a5a8fb9a13cb0e8052d8e8a71633392a15c43b3304` | Polished v3; stored 480-case experiments reference it. |
| `CADMR-Bench/data/cadmr_bench_v4_stale_strength.json` | 34,164,610 | `be5a84866f19912f8f76d752f3eb1368c07e1a5a608bd8daa562ca34c2d314f0` | 50-session stale-strength/haystack revision. |
| `CADMR-Bench/data/cadmr_bench_v7_80each_llm_surface.json` | 5,123,215 | `023944d673c8f2a0bb8d2f7cc0193ef7fc8a89fb25590cd1667141579042471a` | Full 480-case surface regeneration. |
| `CADMR-Bench/data/cadmr_bench_v7_80each_llm_surface_polished.json` | 5,372,563 | `68073a7b10afe501862894fc4e8a951ba9d4c5ecc36a919648fcc6245da0f353` | Polished v7 source for later hard-negative builds. |
| `CADMR-Bench/data/cadmr_bench_v8_hard_80each_60session.json` | 42,526,124 | `b8362a37aa82f8f8f89be408aad3c266bee55aa23cec19333ea97abcf4092fed` | 60-session hard-negative full set; stored full 480-case experiments reference it. |
| `CADMR-Bench/data/cadmr_bench_v19_hard_80each_60session_polished.json` | 43,226,139 | `3d77733d480d16c55fea2decd86aa9b789b22ad5810e5f58774314643b926c56` | Full surface-polish revision; nonrelease. |
| `CADMR-Bench/data/cadmr_bench_v19_hard_80each_60session_surface_polished.json` | 46,464,781 | `1d31e9f2238fbcc9e3bb698841b9f1dff9d92ab9bcd3072148115f2010f573e7` | Additional surface revision; its report records all 480 as naturalness-gate hard failures even though the narrower quality gate passes. |
| `CADMR-Bench/data/cadmr_bench_v20_hard_80each_60session_v18style_directfix.json` | 42,958,707 | `e76461a8e639501a094d39012433a2c468b34e9da4a05b364aef94a45e23d272` | 480-case directfix using v18-style probes/surfaces; nonrelease. |
| `CADMR-Bench/data/cadmr_bench_v20_hard_80each_60session_v18style_polished.json` | 44,715,197 | `424ac7ed3aaa1ccdd1df13b4b70e80eb1faf4bf34333d9eb56901a813c679ca8` | Polished v20; semantic-label source for v21-v26. |
| `CADMR-Bench/data/cadmr_bench_v21_hard_80each_60session_humanized.json` | 52,041,259 | `c1305481445d76be211a524011b523e0d8a3e2f631e0e3936ca4e01888aa9037` | Humanized dialogue build; nonrelease. |
| `CADMR-Bench/data/cadmr_bench_v22_hard_80each_60session_humanized.json` | 54,429,842 | `06bd1ea5327544385fa4deb53c12d01476a2331915b13032776b288107a8545d` | Humanized dialogue iteration; nonrelease. |
| `CADMR-Bench/data/cadmr_bench_v23_hard_80each_60session_humanized.json` | 54,548,068 | `c1c45ab127924ef1f09bcebc938e2e1f294c3e0ce1b6c64bcb3c2fd23e4fcbac` | Humanized dialogue iteration; nonrelease. |
| `CADMR-Bench/data/cadmr_bench_v24_hard_80each_60session_humanized.json` | 54,522,250 | `1a7f0e6385da8c203a09ea50d1d7e073f53474798290cf3f4ade65459a7efc92` | Humanized dialogue iteration; nonrelease. |
| `CADMR-Bench/data/cadmr_bench_v25_hard_80each_60session_humanized.json` | 54,519,567 | `bfa2bb7fc5fb34a3d5597d1c74aefaed3cae2d87e406d91d3f5cf5e7083e7a9e` | Humanized dialogue iteration; nonrelease. |
| `CADMR-Bench/data/cadmr_bench_v26_hard_80each_60session_humanized.json` | 54,429,417 | `9320f291b209208b919adc39d84603a78ee5f355428b30f1819a0357335c1108` | Latest local filename/lineage endpoint; candidate for owner identification only, not canonical. |

## Shared 480-Case Structure

- Cases: 480; unique UIDs: 480; duplicate UIDs: 0.
- Categories: stale_memory 80, constrained_memory 80, subject_referent_shift 80, topic_reentry 80, goal_shift 80, compositional_memory 80.
- Subtypes: stale_memory has `detail_replaced` 56 and six named subtypes at 4 each; constrained_memory has `active_limit` 56 and six named subtypes at 4 each; subject_referent_shift has `ambiguous_reference` 56 and six named subtypes at 4 each; goal_shift has `goal_changed` 56 and six named subtypes at 4 each; topic_reentry has `return_after_interruption` 80; compositional_memory has `multi_memory_constraints` 80.
- Probes: 1,440 total, exactly three per case.
- Ordinary memories and treatment annotations: 1,176 each; active constraints: 240.
- Usage states: USABLE 616, CONSTRAINED 236, STALE 84, NOISE 240, SUSPENDED 0.
- Rubric: 480 flat shared `required`/`forbidden` objects; no shared-plus-dimension-specific rubric.
- Factor fields: legacy `truth_status`, `actionability`, and `blocked_by` are present, but zero of 1,176 annotations has the v0.1 `memory_factors` object covering relevance, validity, temporal status, actionability, and constraint relation.
- Splits: missing on all 480 cases.
- Counterfactual metadata: missing on all 480 cases.
- Release metadata: missing on all 480 cases; release ID and schema version are UNDECLARED.
- Semantic duplication: the 480 cases collapse to 120 exact annotation-semantic cores, each repeated four times. No repeated core is marked as an intentional counterfactual pair.
- V26 history grounding: all 80 topic_reentry cases map every memory ID to a key session and inspected sessions contain the relevant facts in paraphrased form. There is no independent full-history evidence-sufficiency report.

## Version Lineage

| Label | Principal artifact(s) | Count | Main documented change | Status/successor |
|---|---|---:|---|---|
| v0-medium | `cadmr_medium_final.json` / byte-identical `cadmr_bench_v0_medium.json` | 60 | Frozen programmatic medium set | Paper workflow lock; succeeded in a separate workflow branch by v0.1. |
| v1 | `cadmr_bench_v1_long_medium.json` | 60 | Longer 10-20-session histories | Succeeded by v2. The later `v1_long_medium_polished` file is a misleading 480-case alias of polished v3. |
| v2 | `cadmr_bench_v2_natural_long.json` | 60 | Deterministic natural-long dialogue | Succeeded by v3. |
| v3 | Surface variants; completed full artifact `...80each_dedup_fixed_polished.json` | 60/72/300/480 | LLM surface filling, quota completion, repeat repair, polishing | 480-case branch established; experiments stored. |
| v4 | `cadmr_bench_v4_stale_strength.json` | 480 | 50-session histories and stronger separation | Succeeded by hard-negative branch. |
| v5 | `cadmr_bench_v5_fresh_5each_50session_noleak.json` | 30 | Fresh five-per-category pretest and no-leak 50-session history | Pretest only; succeeded by v6. |
| v6 | `cadmr_bench_v6_hard_5each_60session.json` | 30 | 60-session hard negatives, 30-session key gap | Pretest only; succeeded by v7/v8. |
| v7 | `cadmr_bench_v7_80each_llm_surface_polished.json`; separate 30-case pretest | 480/30 | Full 80-per-category surface build and polish | Full-set source for v8 and pretest source for v9-v18. |
| v8 | `cadmr_bench_v8_hard_80each_60session.json`; separate 30-case pretest | 480/30 | Full 60-session hard-negative set | Stored full 480-case experiments; surface branch continues through v19+. |
| v9 | `cadmr_bench_v9_natural_hard_pretest_5each.json` | 30 | Natural hard pretest | Pretest refinement. |
| v10 | `cadmr_bench_v10_rich_hard_pretest_5each.json` | 30 | Richer 100-session/6-turn hard pretest | Pretest refinement. |
| v11 | `cadmr_bench_v11_topic_specific_hard_pretest_5each.json` | 30 | Topic-specific hard histories | Pretest refinement. |
| v12 | Stale-style source/hard-pretest and LLM quality-check variants | 30 each | Stale-style and stricter surface-quality experiments | Multiple pretest branches. |
| v13-v15 | `cadmr_bench_v13/14/15_llm_surface_qualitycheck_5each.json` | 30 each | Repeated strict LLM surface-quality attempts | Pretest refinements; v13-v14 reports are partial, v15 complete. |
| v16 | `cadmr_bench_v16_llm_surface_base_5each.json` and `...hard_5each.json` | 30 | LLM base plus inserted hard history | Pretest refinement. |
| v17 | `cadmr_bench_v17_llm_surface_insert_hard_5each.json` | 30 | Preserved existing surface while inserting hard sessions | Direct predecessor to v18. |
| v18 | Five polished/retry/directfix files | 30 each | LLM hard-surface polish and deterministic repair | Directfix used by stored v18 experiments; no 480-case v18 release exists. |
| v19-v20 | Full polished and v18-style full files | 480 | Apply surface and v18-style probe revisions to the full branch | Nonrelease bridge to v21-v26. |
| v21-v26 | Humanized full files | 480 each | Repeated deterministic topic-aware history rewrites; semantic labels remain locked | Latest endpoint v26; no authority record or result references. |

UID and field comparison confirms one continuous 480-case semantic branch: v3 through v26 retain all 480 UIDs. From v20 through v26, category, subtype, ordinary memories, constraints, memory-treatment labels, gold behavior, and probing queries are unchanged; changes are in haystack sessions/metadata. The actual v18 UIDs are a 30-case subset of v26, but v18 and v26 differ in all 30 compared memory-treatment and gold-behavior objects because the full branch retains legacy field wording while v18 directfix has other surface-level label wording. This is not a documented release migration.

## V18/V26 Versus V0.1

| Property | Actual v18 directfix | Latest 480 endpoint v26 | v0.1 candidate |
|---|---:|---:|---:|
| Cases | 30 | 480 | 60 |
| Categories | 6 x 5 | 6 x 80 | 6 x 10 |
| Memory annotations | 70 | 1,176 | 140 |
| SUSPENDED | 0 | 0 | 12 |
| Factorized `memory_factors` | 0 | 0 | 140 |
| Dimension-specific rubrics | 0 | 0 | 60 cases |
| Explicit concrete-premise audit | absent | absent | 60 PASS, human confirmation pending |
| Counterfactual pairs | absent | absent; 120 unmarked four-case repeated cores | 24 explicit pairs plus 12 nonpaired cases |
| Split metadata | absent | absent | no train/dev/test split in manifest; pair metadata is explicit |
| Release/schema metadata | absent | absent | `cadmr_bench_v0_1_medium_candidate` / `cadmr_bench_schema_v0_1` |
| Manifest/checksum lock | absent | absent | present |
| Human review | no records | no records | packets prepared; all decisions pending |
| Formal protocol | legacy-compatible scripts only | legacy-compatible scripts only | frozen v0.1 protocol, but human judge selection and experiments remain blocked |

## Old-Blocker Resolution Matrix

Because no 480-case v18 exists, this matrix evaluates the latest 480-case endpoint v26 while separately noting what the 30-case v18 sample demonstrates.

| Audit item | Status | Evidence |
|---|---|---|
| A. Concrete Premise Resistance | PARTIALLY_RESOLVED | Metalinguistic memory/status vocabulary is absent. Approximately 320 probes quote or name a concrete candidate detail; 160 subject-shift/goal-shift probes still rely on generic `nearby note` or `earlier goal` wording. Actual v18 covers only 30 cases. |
| B. Dimension-specific rubrics | UNRESOLVED | All 480 cases retain one flat action-oriented rubric for all three probes. |
| C. Topic-reentry grounding | PARTIALLY_RESOLVED | All 80 topic-reentry cases have key-session mappings for all memories and inspected histories contain paraphrased evidence, but no independent evidence-sufficiency audit exists. |
| D. Semantic duplication/counterfactual identity | UNRESOLVED | 120 exact semantic cores are each repeated four times; no pair or intentional-variant metadata exists and no split prevents leakage. |
| E. SUSPENDED coverage | UNRESOLVED | Zero SUSPENDED annotations across all 1,176 memory labels. |
| F. Factorized annotations | UNRESOLVED | Some legacy truth/actionability fields exist, but canonical five-factor annotations and factor-to-state validation are absent. |
| G. Output/evaluator protocol | PARTIALLY_RESOLVED | Prompt builders and legacy evaluators accept arbitrary dataset paths and stored v8 runs show 480-case execution is technically possible. The strict case-level prediction validator can reject missing/duplicate/unknown UIDs, but it is not integrated into evaluator entry points; the frozen protocol hardcodes the v0.1 checksum and 60 records per condition. |

## Evaluator Compatibility

Legacy prompt, baseline, CADMR, judge, and score modules can parse the flat-rubric 480-case files because `schema.effective_gold_behavior` explicitly supports legacy rubrics and command-line data paths are required rather than fixed. Stored v3 and v8 summaries prove technical execution on 480 cases. This is only format compatibility.

The current formal protocol is not release-compatible with any 480-case file. `CADMR-Bench/config/eval_protocol_v0_1.yaml` and its snapshot identify the 60-case v0.1 checksum and require 60 records per model-condition. `prediction_schema.py` is strict but used only by v0.1 tests, not by run/scoring entry points. `score_outputs_v2.py` silently scores whichever known output rows are present and does not itself require complete coverage. A new immutable protocol snapshot, 480-record completeness rule, selected judge configuration, rubric decision, and dataset checksum are required before formal use.

## Human-Review Status

No reviewer form, completed review log, adjudication record, approval history, sampled review report, or full-case review report was found for any v18 or v19-v26 artifact. The v0.1 blind-review packets and pending reviewer YAML files apply only to the 60-case v0.1 checksum and cannot be transferred.

Because v26 has no prior human-reviewed baseline and all 480 histories differ from v25 at the stored-object level, confirmation of changed cases is insufficient. Canonicalization requires full 480-case semantic/context review, with duplicate-core adjudication and a separate risk-focused pass over dim2, topic-reentry grounding, active constraints, and any future SUSPENDED cases. A stratified review may be used as an early screen, but it cannot establish release approval on the current evidence.

## Workflow Misalignment

The writing workflow followed the 60-case branch because BENCH-T03 explicitly locked `cadmr_medium_final.json` on 2026-07-30 from README defaults and the only available release manifest. BENCH-T05 then audited that lock, and BENCH-T05G authorized a narrowly scoped successor only at `cadmr_bench_v0_1_medium_candidate`. Neither the task registry nor section state had any authority record for v18/v19-v26. The data directory's high version numbers were therefore correctly treated as noncanonical under the existing lock, but discovery was incomplete because the 480-case development lineage was not reconciled before the v0.1 remediation task was authorized.

Preserve as reusable conceptual work: BENCH-T01 and BENCH-T02 definitions/taxonomy, subject to a future source re-audit. Preserve as historical evidence: BENCH-T03, BENCH-T04, BENCH-T05, the v0 lock history, and all v0.1 audits. Retire from active release progression after a replacement is approved: BENCH-T05G authorization, BENCH-T05I successor implementation, BENCH-T05H packets, and all v0.1 reviewer materials. They must remain in history, not be deleted or relabeled as v18 review. BENCH-T06 must remain NOT_STARTED and must not use either v0.1 or an undesignated 480-case file.

Files that a later authorized alignment task must update include the canonical release manifest/lock, `CADMR-Bench/README.md`, a new evaluation protocol snapshot, evaluator completeness integration, `writing/sections/03_cadmr_bench/evidence.md`, BENCH-T03 through BENCH-T05 status notes or successor records, `writing/sections/03_cadmr_bench/tasks.yaml`, `writing/task_registry.yaml`, `writing/sections/03_cadmr_bench/section_state.yaml`, `writing/section_registry.yaml`, and `writing/paper_state.yaml`. Manuscript statistics and `writing/results_manifest.yaml` must remain unchanged until a release and authoritative results are separately designated.

## Issue Classification

- BLOCKING: no artifact is both v18 and 480 cases; no 480-case artifact has a release ID, schema version, manifest, checksum lock, or human designation.
- BLOCKING: no v18/v19-v26 human-review evidence exists.
- BLOCKING: dimension-specific rubrics, factorized annotations, SUSPENDED coverage, split metadata, and counterfactual identity are absent from the 480-case lineage.
- BLOCKING: the formal evaluation protocol is checksum/count-locked to v0.1 and is not integrated with strict completeness validation for 480 cases.
- MAJOR: all 480 cases reduce to 120 repeated semantic cores, four cases per core, without intentional-pair metadata.
- MAJOR: v19 surface-polish reports 480 naturalness hard failures; later humanized reports pass only the narrower quality gate and do not document an equivalent naturalness clearance.
- MAJOR: no result summary references v19-v26; the stored `v18` experiments use the 30-case directfix file. A presentation inspection explicitly labels projected 480-result values as predictions rather than completed full runs.
- MINOR: `cadmr_bench_v1_long_medium_polished.json` is byte-identical to a v3 file and is misleading as lineage evidence.
- MINOR: report-internal builder versions do not match filename version numbers, making informal version references ambiguous.

## Recommendation and Exact Next Action

Do not redirect the paper workflow to a presumed `v18` yet and do not start BENCH-T06. The repository owner must first identify whether the intended 480-case `v18` is missing from the workspace or whether one of v19-v26 should be renamed/designated as that release. The strongest discovery candidate for owner confirmation is v26 because it is the terminal local 480-case lineage endpoint, not because it is currently authoritative.

After that explicit decision, register a separately authorized task such as `BENCH-T05J - 480-case canonical-lineage reconciliation and release packaging`. It should freeze the selected source hash, assign a release ID and schema version, create a manifest and provenance chain, decide whether to port the v0.1 factor/rubric/SUSPENDED/counterfactual protocol into 480 cases, integrate strict completeness validation, run automated quality plus naturalness audits, and prepare a new full-review package. Only a subsequent human release approval should replace the v0 lock and unblock a rewritten BENCH-T06.

## Evidence Sources

Primary evidence includes all listed dataset files and reports; `CADMR-Bench/releases/cadmr_bench_v0_1_medium_candidate/`; `CADMR-Bench/config/eval_protocol_v0_1.yaml`; `CADMR-Bench/eval/prediction_schema.py`; `CADMR-Bench/eval/build_eval_prompts.py`; `CADMR-Bench/eval/score_outputs_v2.py`; `CADMR-Bench/eval/protocol.py`; stored v3, v8, and v18 result summaries; `writing/history/BENCH-T03-RELEASE-LOCK-2026-07-30.md`; `writing/history/BENCH-T05G-GOVERNANCE-AUTHORIZATION-2026-07-30.md`; and the section/global workflow registries. Repository Git history is unavailable in this workspace, so lineage claims are based on artifacts, reports, metadata, UID overlap, and field-level comparisons.
