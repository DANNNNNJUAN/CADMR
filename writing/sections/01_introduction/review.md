# Introduction Internal Review

Task: INTRO-T08
Status: COMPLETE
Reviewed file: writing/sections/01_introduction/merged_draft.md
Review outcome: REVISION_REQUIRED
Section approval: PENDING
Overleaf ready: no

## Review Summary

The merged Introduction has a coherent eight-paragraph progression and four distinct contribution categories. Its benchmark and framework descriptions align with repository documentation and implementation. Revision is required before section approval because the literature grounding is incomplete, the gap statement remains broader than the reviewed evidence supports, the scheduling example and verification description need narrower wording, the empirical contribution lacks authoritative results, and the claim registry retains an unapproved use of “systematic.”

The scheduling vignette is approved as the working Introduction example subject to the exact wording correction in finding M2. The review does not approve the Introduction or any individual contribution claim.

## BLOCKING Findings

### B1. Missing verified local citations

- Paragraph or contribution affected: Paragraphs 1–3.
- Exact wording: “Long-term memory allows LLM assistants and agents to preserve useful user and task information across interactions that exceed a single context window.”
- Exact wording: “Systems such as Mem0, A-MEM, and RMM develop complementary approaches to memory construction, adaptive organization, and retrieval.”
- Exact wording: “Existing benchmarks, including LoCoMo and LongMemEval, primarily examine recall and reasoning over long or multi-session histories.”
- Exact wording: “STALE extends this evaluation scope to memories invalidated by later evidence, including premise resistance and behavioral adaptation, while How Memory Management Impacts LLM Agents examines how memory addition, deletion, and retrieved experience shape later agent behavior.”
- Reason: `writing/citation_manifest.yaml` registers no verified citation keys. These literature and foundational statements cannot be citation-grounded in the manuscript until local references are registered.
- Exact recommended revision: Retain the statements only with verified local citations attached to the corresponding foundational claim and each named work. Until then, preserve: “TODO-CITATION: verified local citation keys are required for these works and for any foundational long-term-memory or retrieval claims retained in this paragraph.”
- Must be resolved before section approval: yes.
- Blocks Overleaf export: yes.

### B2. Empirical contribution lacks authoritative result evidence

- Paragraph or contribution affected: Contribution 4.
- Exact wording: “We design an empirical and diagnostic evaluation across models, retrieval and memory baselines, the three evaluation dimensions, six benchmark categories, component ablations, and case-level analyses.”
- Reason: `writing/results_manifest.yaml` contains candidate files but no authoritative results or result IDs. The wording is acceptable only as a provisional evaluation plan and cannot become a finalized empirical-finding contribution.
- Exact recommended revision for the current provisional draft: “We design an empirical and diagnostic evaluation across models, retrieval and memory baselines, the three evaluation dimensions, six benchmark categories, component ablations, and case-level analyses. TODO-EVIDENCE: final contribution wording must report only findings supported by human-designated authoritative result sources.”
- Exact required final-form action: Replace “We design...” with “We conduct...” and add only verified findings after authoritative result sources are designated; do not add improvements, superiority, effectiveness, robustness, or statistical significance without direct evidence.
- Must be resolved before section approval: yes, unless the human researcher explicitly approves retaining an evaluation-design contribution.
- Blocks Overleaf export: yes.

### B3. CADMR expansion remains unresolved

- Paragraph or contribution affected: Paragraph 8, Contribution 3, and section metadata.
- Exact wording: “CADMR” is used without expansion, while the metadata preserves “TODO-HUMAN-DECISION: confirm the exact expansion of CADMR.”
- Reason: `writing/terminology.yaml` marks CADMR as PROPOSED and states that its exact expansion is unverified. The present unexpanded use is safe, but the unresolved human decision prevents final terminology approval.
- Exact recommended revision: Continue to use “CADMR” without expansion until the human researcher either supplies the approved full form or explicitly approves leaving the acronym unexpanded.
- Must be resolved before section approval: yes.
- Blocks Overleaf export: yes.

## MAJOR Findings

### M1. Literature-gap wording is too broad

- Paragraph or contribution affected: Paragraph 3.
- Exact wording: “Existing evaluations do not yet jointly examine whether memories remain appropriate across changes in state, subject, goal, topic, and active constraints, whether multiple memories are composed correctly, and whether the resulting judgment is translated into downstream behavior.”
- Reason: This wording can be read as a universal claim about existing evaluations. It does not sufficiently foreground that STALE already examines invalidated memory, premise resistance, and behavioral adaptation.
- Exact recommended revision: “Taken together, the systems and benchmarks considered here do not yet jointly characterize the broader judgment-to-action process across changes in state, subject, goal, topic, and active constraints, multi-memory composition, and consistency between memory judgments and downstream behavior. This positioning recognizes that STALE already examines invalidated memory, premise resistance, and behavioral adaptation, while identifying the broader forms of contextual change and memory use evaluated by CADMR.”
- Must be resolved before section approval: yes.
- Blocks Overleaf export: yes.

### M2. Motivating-example contrast overgeneralizes retrieval-oriented systems

- Paragraph or contribution affected: Paragraph 4.
- Exact wording: “When asked to schedule the usual review, a retrieval-oriented response may choose Friday afternoon.”
- Reason: The phrase can imply that retrieval systems as a class fail on the example. The intended failure is direct application of a retrieved preference without a current-usability check.
- Exact recommended revision: “When asked to schedule the usual review, a system that directly applies the retrieved preference without checking its current usability may schedule the review for Friday afternoon.”
- Must be resolved before section approval: yes.
- Blocks Overleaf export: yes.
- Review determination: The scheduling vignette is approved as the working Introduction example subject to this correction. The ordinary Friday-afternoon preference remains relevant and valid; the current-week travel availability remains a separate active constraint; no internal usage-state label appears in the prose.

### M3. “Non-noop verifier” is implementation jargon

- Paragraph or contribution affected: Paragraph 8 and the corresponding framework contribution framing.
- Exact wording: “When a non-noop verifier is configured, detected eligible conflicts between the initial response and structured memory judgments can trigger conditional revision.”
- Reason: “Non-noop” accurately distinguishes the substantive verifier from the default implementation, but it is code-oriented terminology that is inappropriate at Introduction level.
- Exact recommended revision: “When response verification is enabled, eligible conflicts between the initial response and the structured memory judgments can conditionally trigger revision.”
- Must be resolved before section approval: yes.
- Blocks Overleaf export: yes.
- Implementation fidelity: preserved. The pipeline revises only when verification is enabled and reports eligible conflict types; the wording does not imply that verification always causes revision or guarantees correctness.

### M4. Contribution 4 conflicts with the claim registry

- Paragraph or contribution affected: Contribution 4 and `INTRO-C04` in `writing/claims.yaml`.
- Exact wording in merged draft: “We design an empirical and diagnostic evaluation...”
- Exact wording in claim registry: “The paper provisionally designs systematic empirical and diagnostic evaluation...”
- Reason: The merged draft correctly omits “systematic” because no approved experimental protocol is registered, but the claim registry still retains it. This creates a controlled-writing inconsistency.
- Exact recommended revision for the claim registry during INTRO-T09: “The paper provisionally designs an empirical and diagnostic evaluation across models, baselines, dimensions, categories, ablations, and case-level analyses without asserting unverified findings.”
- Must be resolved before section approval: yes.
- Blocks Overleaf export: yes.

## MINOR Findings

### N1. “Correct answer” should use response-level terminology

- Paragraph or contribution affected: Paragraph 6.
- Exact wording: “Yet a correct usability judgment does not guarantee a correct answer: generation may still reuse inappropriate content, overlook an active constraint, or fail to combine multiple usable memories.”
- Reason: “Appropriate final response” better matches the paper’s distinction between intermediate memory judgment and behavioral adaptation and avoids reducing evaluation to factual answer correctness.
- Exact recommended revision: “Yet a correct usability judgment does not guarantee an appropriate final response: generation may still reuse inappropriate content, overlook an active constraint, or fail to combine multiple usable memories.”
- Must be resolved before section approval: yes.
- Blocks Overleaf export: no by itself.

### N2. Contribution 2 repeats the full benchmark-dimension definitions

- Paragraph or contribution affected: Contribution 2.
- Exact wording: “Usability Resolution assesses which memories may guide a response; Premise Resistance assesses whether models resist misleading premises derived from memories that are no longer usable in the current context; and Action Adaptation assesses whether final behavior follows the usability judgment and active constraints.”
- Reason: Paragraph 7 already defines all three dimensions. Repeating the complete definitions weakens concision in the contribution list.
- Exact recommended revision: “We introduce CADMR-Bench for evaluating dynamic memory usability through Usability Resolution, Premise Resistance, and Action Adaptation, distinguishing intermediate memory judgment from downstream behavior.”
- Must be resolved before section approval: recommended, but not independently blocking.
- Blocks Overleaf export: no by itself.

## STYLE Findings

### S1. Causal transition in the opening is stronger than necessary

- Paragraph or contribution affected: Paragraph 1.
- Exact wording: “Current systems consequently emphasize persistent storage, extraction, consolidation, organization, and retrieval.”
- Reason: “Consequently” implies a causal progression that the uncited opening does not establish, and “current systems” is broader than needed.
- Exact recommended revision: “Recent systems have increasingly emphasized persistent storage, extraction, consolidation, organization, and retrieval.”
- Must be resolved before section approval: recommended.
- Blocks Overleaf export: no by itself.

## Contribution Review

- Contribution 1: Retain the unified usability-reasoning framing. It contains no first, only, best, or comparable novelty claim. Status remains PROPOSED with human approval PENDING.
- Contribution 2: Retain CADMR-Bench and the judgment-to-behavior distinction, but use the shortened wording in N2.
- Contribution 3: Retain separate ordinary-memory and active-constraint representations, factorized attributes, logical normalization, deterministic usage-state derivation, and conditional verification and revision. Use the response-verification wording in M3 and avoid implementation jargon.
- Contribution 4: Retain only as a provisional empirical and diagnostic evaluation contribution. Preserve TODO-EVIDENCE and do not represent the plan as a completed empirical finding.

## Citation Requirements

- Foundational long-term memory or retrieval work: supports the claim that persistent memory carries information beyond one interaction or context window and motivates storage, extraction, consolidation, organization, and retrieval.
- Mem0: supports “complementary approaches to memory construction, adaptive organization, and retrieval,” specifically the characterization attributed to Mem0.
- A-MEM: supports the same sentence’s adaptive memory-organization characterization.
- RMM: supports the same sentence’s long-term personalized-memory and retrieval characterization.
- LoCoMo: supports the claim about evaluation over long or multi-session histories.
- LongMemEval: supports the claim about recall and reasoning over long or multi-session histories.
- STALE: supports the statement that it evaluates memories invalidated by later evidence, premise resistance, and behavioral adaptation.
- How Memory Management Impacts LLM Agents: supports the statement that memory addition, deletion, and retrieved experience affect later agent behavior.
- Comparative gap: the narrowed paragraph 3 statement requires the verified set above and should be presented as a synthesis of the systems and benchmarks considered, not as a universal absence claim.

No verified local citation keys are currently registered, and none are invented in this review.

## Empirical-Evidence Requirements

- Human-designated authoritative result sources.
- Registered result IDs for any findings used in Contribution 4.
- Approved models, baselines, metrics, dimensions, categories, and ablation scope.
- Direct support for any comparative finding or improvement claim.
- Applicable statistical tests before any statistical-significance claim.
- A human decision on whether Contribution 4 remains an evaluation-design contribution or becomes a completed empirical contribution.

## Terminology Review

- `CADMR`: canonical usage is consistent, but expansion remains unresolved.
- `CADMR-Bench`: consistent with `writing/terminology.yaml` and repository documentation.
- `memory relevance`, `memory validity`, `memory usability`, and `behavioral adaptation`: distinguished consistently.
- `Usability Resolution`, `Premise Resistance`, and `Action Adaptation`: capitalization and benchmark meanings are consistent.
- `behavioral adaptation` names the general concept; `Action Adaptation` names the benchmark dimension. This distinction should be retained.
- `factorized usability reasoning`, `logical normalization`, and deterministic usage-state derivation: aligned with implementation.
- `non-noop verifier`: implementation-aligned but unsuitable for Introduction prose; replace as specified in M3.
- Product-oriented or promotional language: none identified.

## Claim-Registry Consistency

- `INTRO-C01`: consistent with the unified usability-reasoning contribution; remains PROPOSED/PENDING.
- `INTRO-C02`: consistent in substance; contribution wording should be shortened without changing claim scope; remains PROPOSED/PENDING.
- `INTRO-C03`: consistent with implementation; Introduction wording should remove verifier jargon; remains PROPOSED/PENDING.
- `INTRO-C04`: inconsistent because the registry retains “systematic.” Apply M4 during INTRO-T09. Evidence status must remain TODO-EVIDENCE and approval PENDING.

## INTRO-T09 Revision Checklist

1. Replace paragraph 1’s “Current systems consequently emphasize...” sentence with S1.
2. Attach verified local references to the exact literature statements listed in B1; preserve TODO-CITATION until keys exist.
3. Replace the broad paragraph 3 gap wording with M1 and verify it against the registered literature.
4. Apply the approved scheduling-vignette correction in M2.
5. Replace “correct answer” with “appropriate final response” using N1.
6. Replace “non-noop verifier” with the response-verification wording in M3.
7. Shorten Contribution 2 using N2.
8. Keep Contribution 1 unchanged in scope and free of novelty claims.
9. Preserve Contribution 3’s repository-supported components while removing implementation jargon.
10. Keep Contribution 4 provisional and preserve TODO-EVIDENCE until authoritative results are designated.
11. Remove “systematic” from `INTRO-C04` in the claim registry using M4.
12. Resolve the CADMR expansion decision or continue using the acronym unexpanded by explicit human approval.
13. Keep all individual claims PROPOSED/PENDING and do not approve or export the section.

## Review Decision

The Introduction should remain `REVISION_REQUIRED`. INTRO-T08 is complete, and INTRO-T09 is dependency-ready as the next recommended human revision task. The section is not approved and is not Overleaf-ready.

## INTRO-T09 Resolution Status

This review remains the source record for INTRO-T09. The human-guided revision applied S1, M1–M4, N1–N2, and the approved Contribution 3 wording. The current status of the original blocking findings is:

- B1 remains unresolved: verified local citation keys are still missing and citation grounding blocks section approval and Overleaf readiness.
- B2 remains unresolved: no authoritative empirical result sources are registered, so Contribution 4 remains provisional with TODO-EVIDENCE.
- B3 is resolved by explicit human decision: CADMR is treated as the canonical proper name of the framework and is not expanded in the current manuscript. No expansion TODO remains in the revised manuscript, claim registry, or terminology registry.

The scheduling vignette is approved as the working Introduction example with the M2 wording applied. No individual contribution claim or section was approved during INTRO-T09.
