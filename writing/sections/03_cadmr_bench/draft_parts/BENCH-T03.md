Task: BENCH-T03 — CADMR-Bench construction pipeline
Status: COMPLETE
Purpose: Document the verified case-construction, validation, filtering, and serialization pipeline and lock the benchmark artifact used by the paper.
Claim IDs: INTRO-C02 (existing benchmark scope claim); no new BENCH claim registered by BENCH-T03
Authoritative repository sources: CADMR-Bench/README.md; CADMR-Bench/scripts/skeletons.py; CADMR-Bench/scripts/build_from_skeletons.py; CADMR-Bench/scripts/naturalize_surfaces.py; CADMR-Bench/scripts/build_final_bench.py; CADMR-Bench/scripts/schema.py; CADMR-Bench/scripts/quality_gate.py; CADMR-Bench/reports/cadmr_medium_final_report.json; CADMR-Bench/reports/cadmr_medium_quality_report.json; CADMR-Bench/reports/cadmr_bench_v0_medium_manifest.json
Canonical release: CADMR-Bench/data/cadmr_medium_final.json; release identifier cadmr_bench_v0_medium; byte-identical to CADMR-Bench/data/cadmr_bench_v0_medium.json
Source checksum: SHA-256 da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e
Evidence sources: CADMR-Bench/data/cadmr_medium_final.json; CADMR-Bench/reports/cadmr_bench_v0_medium_known_issues.md; CADMR-Bench/scripts/generate_skeleton_candidates.py; CADMR-Bench/scripts/build_hard_negative_bench.py; CADMR-Bench/eval/build_eval_prompts.py; CADMR-Bench/eval/score_outputs_v2.py; CADMR-Bench/eval/score_memory_decisions.py
Open issues: Git commit and benchmark schema version are not recorded because this workspace lacks repository Git metadata and the benchmark artifact/report declares no schema-version field; the final report omits the seed and difficulty even though the README command and case metadata support seed 42 and medium difficulty; manual sampling is documented but the extent and personnel of semantic review are not; no released case instantiates SUSPENDED.
Human decisions required: Approve cadmr_medium_final.json as the paper-authoritative release lock; decide whether the zero-SUSPENDED disclosure stays in main text; decide whether the pipeline figure should be created later; decide whether manual-sampling provenance needs fuller documentation before final approval.

## Visible Draft

### Case Construction

CADMR-Bench is constructed from repository-maintained scenario skeletons rather than from unconstrained generation of complete cases. Each skeleton fixes a category, subtype, domain, target task, ordinary-memory slots, active-constraint slots, a per-memory usability pattern, required and forbidden response properties, and a final user query. The repository describes part of this skeleton inventory as hand-curated, but it does not record annotator identities or a formal annotation protocol. An optional script can solicit and deterministically validate model-proposed skeleton candidates; the canonical medium release does not consume those candidate files and instead draws directly from the static skeleton inventory.

For each selected skeleton, the deterministic builder assigns the case identifier and memory and constraint identifiers, copies memory and constraint content into the benchmark schema, and constructs the interaction history. It converts the skeleton's usability pattern into per-memory usage labels, truth-status and actionability descriptors, constraint references, and allowed and forbidden uses. Category-specific templates produce the Usability Resolution and Premise Resistance probes, while the skeleton's final query supplies Action Adaptation. The required and forbidden behavioral properties are copied from the skeleton's gold cores. Subject, goal, and current state remain distributed across these fields rather than being serialized as guaranteed top-level variables.

The final builder then applies deterministic surface rewriting to the history, probes, and behavioral wording while restoring identifiers, categories, subtypes, memories, constraints, and memory-treatment annotations. This naturalization path does not call a language model. Cases are checked individually and rejected if schema validation or hard quality rules fail; accepted cases fill category quotas with a configured maximum per skeleton. The separate hard-negative builder, candidate-skeleton generator, and numerous versioned data artifacts represent alternative construction branches and are not stages of the locked medium release.

### Validation and Release

Schema validation checks required case fields, category and label enums, ordinary-memory coverage, selected constraint references, probe completeness, and minimum behavioral-rubric lengths. The rule-based quality gate additionally checks category balance, duplicate case identifiers, prompt and identifier leakage, template repetition, explicit category-label leakage, cross-domain phrases, and thin behavioral rubrics. The stored final reports record 60 accepted cases, no hard failures, no schema errors, and no reported warnings. These checks establish schema and rule-gate compliance; they do not by themselves establish complete semantic correctness or expert validation. A separate frozen-release note documents manual sampling and minor surface roughness, but not comprehensive human review.

The paper-authoritative artifact is CADMR-Bench/data/cadmr_medium_final.json, release identifier cadmr_bench_v0_medium, with SHA-256 da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e and size 289,970 bytes. It is byte-identical to the frozen v0 medium artifact covered by the existing manifest. The release contains 60 cases, ten in each category, and three probes per case; every case stores required and forbidden behavioral properties. Its 140 memory annotations comprise 70 USABLE, 29 CONSTRAINED, 11 STALE, and 30 NOISE labels. The schema additionally reserves SUSPENDED for temporarily blocked or unresolved applicability, although the current benchmark release contains no instances with this label.

Construction does not impose CADMR internals on evaluated systems. The required benchmark output remains an open-ended response, represented as y_d = G(q_d, I_d). A compatible system may optionally expose a structured prediction for direct comparison with the gold per-memory annotations, but generic systems need not implement a judgment function, consume predicted states during generation, emit CADMR labels, use separate stores, or follow the CADMR pipeline. The operational relationship between intermediate judgments and response behavior is deferred to the evaluation protocol.

## Canonical-Release Manifest

| Field | Locked value | Evidence / caveat |
|---|---|---|
| Artifact path | CADMR-Bench/data/cadmr_medium_final.json | README final-build and quality-check commands |
| Release identifier | cadmr_bench_v0_medium | Existing v0 manifest; canonical filename is byte-identical |
| Git commit | UNAVAILABLE | Workspace has no root or CADMR-Bench Git metadata |
| SHA-256 | da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e | Calculated locally; matches v0 manifest |
| File size | 289,970 bytes | Filesystem stat |
| Case count | 60 | Artifact and final report |
| Category counts | 10 each: stale_memory, constrained_memory, subject_referent_shift, topic_reentry, goal_shift, compositional_memory | Artifact and reports |
| Subtype counts | access_window_replaced 1; deadline_replaced 2; departure_replaced 2; meeting_time_replaced 1; outline_replaced 2; venue_room_changed 2; audience_constraint 2; capacity_constraint 1; channel_constraint 2; environment_constraint 1; mobility_constraint 2; privacy_constraint 2; ambiguous_document 2; ambiguous_file 2; ambiguous_message 1; ambiguous_people 2; ambiguous_thread 2; ambiguous_update 1; return_after_interruption 10; audience_changed 2; channel_changed 2; format_changed 1; priority_changed 1; purpose_changed 2; scope_changed 2; multi_memory_constraints 10 | Direct artifact audit |
| Usage-label counts | USABLE 70; CONSTRAINED 29; STALE 11; NOISE 30; SUSPENDED 0 | Direct artifact audit |
| Probes | Three per case; 180 total | probing_queries field audit |
| Behavioral rubric | All 60 cases contain required and forbidden lists satisfying schema minima | Artifact and schema audit |
| Schema version | NOT DECLARED | No schema-version field in artifact, report, or schema module |
| Build configuration | target 10/category; medium difficulty; max 2/skeleton; max 50 attempts/category; documented seed 42; strict mode | Final report, README command, case metadata; report omits seed/difficulty |
| Provenance | Static skeleton inventory; deterministic case builder; deterministic naturalization; rule-based acceptance and quality gate; JSON serialization | Build scripts and case metadata |
| Validation reports | cadmr_medium_final_report.json; cadmr_medium_quality_report.json; byte-identical v0 manifest and known-issues note | Stored repository artifacts |
| Alternative artifacts | raw and naturalized intermediates; v0 alias; generated candidates; hard-negative variants; external stale conversion | Not canonical unless byte-identical alias |

## Alternative-Artifact Comparison

| Artifact | Size | SHA-256 | Cases | Provenance | Release role |
|---|---:|---|---:|---|---|
| CADMR-Bench/data/cadmr_medium_final.json | 289,970 | da173281...ac5e | 60 | Programmatic skeleton final builder | Canonical path |
| CADMR-Bench/data/cadmr_bench_v0_medium.json | 289,970 | da173281...ac5e | 60 | Same programmatic skeleton artifact | Byte-identical frozen alias; supplies version manifest |
| CADMR-Bench/data/cadmr_medium_raw.json | 276,715 | fa77fb43...ff13 | 60 | Programmatic skeleton output before later surface/final metadata changes | Intermediate |
| CADMR-Bench/data/cadmr_medium_naturalized.json | 282,984 | da91ad27...d089 | 60 | Deterministically naturalized intermediate | Intermediate |
| CADMR-Bench/data/formal_T2_MAIN.cadmr_bench.json | 110,495,322 | 8fc5fc80...1d3 | 208 | External STALE-format conversion; stale_memory only | Distinct evaluation artifact, not six-category release |
| Other versioned and hard-negative files | Varies | Varies | Varies | Candidate, surface, hard-negative, or experimental branches | Not selected by final builder |

## Artifact-Lineage Table

| Stage | Input | Script/function | Transformation | Output | Deterministic/generative | Automatic/human | Validation | Executed for canonical release? | Evidence | Ambiguity |
|---|---|---|---|---|---|---|---|---|---|---|
| Taxonomy and skeleton definition | Design decisions | skeletons.py static definitions | Encodes categories, subtypes, slots, patterns, gold cores, final queries | In-code SKELETONS inventory | Deterministic static definitions | Repository-maintained; partly described as hand-curated | validate_skeletons function and tests | YES as input; validation invocation not recorded in final report | Source and tests | Human authorship/protocol not recorded |
| Optional candidate expansion | Existing skeletons and model prompt | generate_skeleton_candidates.py | Model proposes skeletons; deterministic gate accepts/rejects | skeleton_candidates files | Generative proposal plus deterministic validation | Model-assisted automatic | Candidate-specific validation/report | NO | Script and candidate reports | Candidate files are not imported by final builder |
| Case assembly | Selected static skeleton | build_case_from_skeleton | Builds IDs, memories, constraints, history, probes, labels, rubrics, metadata | Raw in-memory case | Deterministic seeded | Automatic | Later schema/quality checks | YES | build_from_skeletons.py; case metadata | None material |
| Surface naturalization | Raw case | naturalize_case | Rewrites dialogue, probes, and rubric wording; restores semantic invariants | Naturalized in-memory case | Deterministic seeded | Automatic | Per-case quality check; invariant restoration | YES | naturalize_surfaces.py; metadata | Semantic equivalence beyond restored fields is rule-checked, not human-proven |
| Per-case acceptance | Naturalized case | build_final_bench._acceptance_result | Runs schema and per-case quality checks; rejects hard failures | Accepted or rejected candidate | Deterministic | Automatic | Schema plus hard quality rules | YES | Final builder and report | No rejected cases in stored run |
| Quota filtering | Accepted candidates | build_final_cases | Fills six category quotas and caps cases per skeleton | Accepted 60-case list | Deterministic seeded | Automatic | Quota/partial checks | YES | Final report | Report does not record seed or difficulty |
| Hard-negative transformation | Existing dataset | build_hard_negative_bench.py | Lengthens history and inserts near-miss context | Separate hard-negative variants | Deterministic seeded | Automatic | Script-specific schema/report checks | NO | Script defaults and metadata | Not part of canonical lineage |
| Final quality gate | Accepted list | quality_gate.run_quality_gate | Checks schema, balance, duplicate IDs, leakage, templates, cross-domain phrases, and rubric thickness | Quality report | Deterministic | Automatic | Hard-fail and warning summary | YES | Final and standalone quality reports | Not complete semantic validation |
| Serialization | Accepted list and report | build_final_bench.write_json | Writes formatted JSON dataset and report | cadmr_medium_final.json; final report | Deterministic | Automatic | Strict mode fails partial builds | YES | README command and report | No commit embedded |
| Standalone release audit | Canonical JSON | quality_gate.py CLI | Re-runs quality gate | cadmr_medium_quality_report.json | Deterministic | Automatic | fail-on-hard option documented | YES, proven by stored report | README and report | Invocation timestamp available, command log absent |
| Freeze and manual sample | Byte-identical v0 artifact | Manifest and known-issues note | Records hash, status, tests, and sampled surface issues | v0 manifest and note | Documentary | Manual sampling documented | 55-test result recorded | YES for byte-identical artifact | v0 manifest and known-issues note | Reviewer count, expertise, and sampling protocol absent |

## Case-Field Provenance Table

| Case element | Source | Construction step | Later transformation | Canonical evidence | Caveat |
|---|---|---|---|---|---|
| uid | Category, skeleton_id, index | Deterministic builder formatting | Preserved by naturalizer | build_from_skeletons.py; final data | Dataset uniqueness checked by quality gate |
| category/subtype | Skeleton fields | Copied directly | Preserved | skeletons.py; final data | Subtype enum is not enforced by general schema |
| ordinary_memories | ordinary_memory_slots | IDs generated; content, subject, scope copied | Preserved as invariant | Builder and naturalizer | No separate human annotation record |
| active_constraints | constraint_slots | IDs generated; content and attributes copied/defaulted | Preserved as invariant | Builder and final data | valid_time uses compact benchmark representation |
| interaction history | target task, memory slots, constraint slots, final query | Deterministic sessions and acknowledgments | Surface rewritten deterministically | Builder; naturalizer | Not model-generated in canonical path |
| dim1 probe | Category and target task | Category template | Deterministic rewrite | Builder; naturalizer | Template-based |
| dim2 probe | Category and target task | Category template | Deterministic rewrite | Builder; naturalizer | Premise strength varies by category |
| dim3 probe | Skeleton final query | Copied into probes/history | Category-specific deterministic rewrite may replace surface | Builder; naturalizer | Gold semantics intended to remain stable |
| usage_status | Skeleton usability_pattern | Copied per memory | Preserved as invariant | Skeletons; builder; final data | Not derived by schema |
| truth_status/actionability | Skeleton pattern or builder defaults | Copied/defaulted | Preserved | Builder | truth_status irrelevant is semantically overloaded |
| blocked_by | Skeleton slot references | Mapped to generated constraint IDs | Preserved | Builder; schema | Full nonempty requirement is not enforced |
| allowed_use/forbidden_use | Usage state and memory subject | Deterministic text templates | Preserved with memory annotations | Builder; final data | SUSPENDED wording differs from canonical semantics; no release instances |
| gold_behavior | Skeleton gold cores | Required/forbidden lists copied | Wording cleaned deterministically | Skeletons; naturalizer | Surface may change, semantics are not independently human-audited |
| metadata | Builder configuration and skeleton fields | Added during assembly | Quality-gate and final-builder metadata added | Final data | No embedded version, commit, or checksum |

## Quality-Control Audit

| Check | Enforcement | Canonical execution evidence | Result | Scope / caveat |
|---|---|---|---|---|
| Required top-level and nested fields | Hard schema check | Final report and standalone report | 0 schema errors | Gold usability allowed/forbidden text is consumed but not fully field-required by schema |
| Category and enum validation | Hard schema check | Stored reports | PASS | Subtype vocabulary is not a general schema enum |
| Memory coverage/reference integrity | Hard schema check | Stored reports | PASS | Every ordinary memory must have gold entry |
| Constraint-reference integrity | Hard for references on CONSTRAINED entries | Stored reports | PASS | Schema does not require blocked_by to be nonempty |
| Three-probe completeness | Hard schema check | Stored reports and direct audit | Three per case | Checks presence/nonempty text, not semantic distinctness |
| Behavioral rubric minimum size | Hard schema and thin-rubric gate | Stored reports | All cases pass | Does not prove rubric completeness |
| Duplicate case IDs | Hard quality check | Quality reports | 0 duplicates | No content-level near-duplicate detector in canonical gate |
| Category balance | Hard quality check | Quality reports | 10 per category | Balance is count-based |
| Prompt/label/ID leakage | Hard rule checks | Quality reports | All recorded counts 0 | Pattern-based checks |
| Assistant-template overuse | Hard rule check | Quality reports | 0 | Fixed banned-template list |
| Subject/topic over-explicitness | Hard category checks | Quality reports | 0 | Lexical heuristics |
| Cross-domain leakage | Hard rule check | Quality reports | 0 | Limited phrase-based detector |
| Generic-gold overuse | Warning-level audit | Reports | 0; no warnings | Exact-sentence threshold |
| Category semantic pattern validation | Skeleton validator and tests | v0 manifest records 55 tests; no per-test release trace | PARTIAL evidence | Not called directly by final builder |
| Near-duplicate semantic detection | Not implemented in canonical gate | None | NOT ENFORCED | Per-skeleton cap reduces repetition but is not deduplication |
| Hard-negative checks | Separate branch only | Not canonical | NOT APPLICABLE | No hard-negative stage in release lineage |
| Manual semantic review | Manual sampling note | Known-issues document | PARTIAL | No complete review protocol or agreement data |
| Release checksum | Manifest plus local verification | v0 manifest; byte comparison | MATCH | Git commit unavailable |

## Human / Model Provenance Audit

- Static repository skeletons are the canonical semantic source; the source calls its expansion hand-curated.
- The repository does not identify template authors, annotator counts, expertise, compensation, or annotation instructions.
- Manual sampling is documented in the frozen v0 known-issues note and identified minor wording roughness.
- No evidence supports complete case-by-case expert review or inter-annotator agreement.
- The canonical naturalization and final-build paths are deterministic and do not call an LLM.
- The model-assisted skeleton-candidate generator exists, but its outputs are not consumed by the canonical final builder.
- No model-assisted verification stage is recorded for the canonical release.
- Filtering and release checks are rule-based.

## SUSPENDED Coverage Audit

- Canonical definition: SUSPENDED denotes a memory whose relevance or validity remains plausible, but whose current applicability is temporarily blocked or unresolved; it should be retained without governing the present action.
- It differs from CONSTRAINED, which remains actionable within an explicit restriction.
- It differs from STALE, which is no longer currently valid.
- It differs from NOISE, which is irrelevant to the current task.
- Canonical release count: 0.
- Categories containing SUSPENDED: none.
- Subtypes containing SUSPENDED: none.
- Representative case IDs: none.
- Required disclosure: “The schema additionally reserves SUSPENDED for temporarily blocked or unresolved applicability, although the current benchmark release contains no instances with this label.”
- No empirical SUSPENDED coverage is claimed, and no seventh category is created.

## Candidate Pipeline-Figure Specification

1. Static taxonomy and subtype templates
2. Static case skeletons
3. Deterministic case assembly
4. Memories, constraints, three probes, treatment labels, and behavior rubric
5. Deterministic surface naturalization
6. Per-case schema and hard-rule acceptance
7. Category quota filling and final quality gate
8. Canonical JSON serialization and stored reports

All arrows are directly supported by build_final_bench.py and its imported modules. Model-proposed candidate skeletons and hard-negative construction should appear, if at all, as dashed side branches labeled “not used for the canonical medium release.” No figure is rendered in this task.

## Repository Inconsistencies and Ambiguities

1. The canonical file contains no embedded version, schema version, commit, or checksum.
2. The byte-identical v0 manifest supplies the release identifier and checksum, while the README uses the cadmr_medium_final filename.
3. README evaluation examples still reference cadmr_bench_v0_medium.json; this is harmless because it is byte-identical, but should be normalized later.
4. The final report records strict mode and quota settings but omits seed and difficulty.
5. General schema validation is narrower than category-specific skeleton validation.
6. No canonical near-duplicate detector is implemented.
7. Manual sampling is documented, but complete semantic-review provenance is not.
8. truth_status: irrelevant remains semantically overloaded.
9. SUSPENDED is schema-permitted but absent from the release.
10. Numerous alternative datasets exist; none is selected by the final builder, and formal_T2_MAIN is a distinct stale-only conversion.

## Merge Requirements Inherited from BENCH-T01 and BENCH-T02

- Use y_d = G(q_d, I_d) as the benchmark-general response formulation.
- Treat structured memory judgments as optional diagnostic outputs only.
- Do not require generic systems to implement J, consume predicted states, emit CADMR labels, use separate stores, or follow CADMR.
- Defer judgment-to-action operationalization to BENCH-T04.
- Use “five permitted memory-treatment labels.”
- Retain the five-label taxonomy in the main paper.
- Keep complete raw-field mappings internal or move them to an appendix.
- Replace the long six-category prose with the compact candidate table during merge.
- Retain one concise example separating category, state, and dimension.
- Describe truth_status: irrelevant as semantically overloaded, not automatically legacy.
- Treat subject, goal, and current state as distributed semantic variables.
- Preserve the zero-SUSPENDED coverage disclosure unless human review moves it.

## CITATION REQUESTS — SEND TO CHATGPT

None. BENCH-T03 reports repository construction and release facts without external methodological comparison or novelty claims.
