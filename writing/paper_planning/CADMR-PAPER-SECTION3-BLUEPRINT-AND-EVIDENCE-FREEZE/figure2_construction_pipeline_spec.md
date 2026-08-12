# Figure 2 Specification: CADMR-Bench Construction Pipeline

## Purpose

Show how a semantic case becomes a validated Core record and, later, a
semantics-preserving Long history. The figure explains scientific construction,
not repository governance.

## Layout

Use one horizontal flow with seven numbered stages:

1. **Semantic core**
   - scenario category;
   - task and requested artifact;
   - canonical memories;
   - current behavioral boundary.
2. **Visible interaction history**
   - evidence-bearing turns;
   - updates and active constraints;
   - current query.
3. **Memory-factor annotations**
   - five-factor tuple per memory;
   - usage state and policy.
4. **Probes and rubrics**
   - treatment;
   - premise-stress;
   - execution;
   - required and forbidden observable behavior.
5. **Counterpart construction**
   - optional pair membership;
   - one principal intervention;
   - policy delta and invariants.
6. **Long-context packaging**
   - chronological sessions;
   - distractors and contextual distance;
   - semantic and pair invariance.
7. **Human review and release validation**
   - direct correction or replacement;
   - answerability, leakage, duplicate, reference, and rebuild checks.

## Required Arrows and Annotations

- A direct arrow connects every stage from 1 through 7.
- A thin return arrow from review to the semantic core is labeled
  `local correction or replacement`; it must not imply automatic gold creation.
- A brace under stages 1--5 is labeled `Core semantic authority`.
- A brace under stage 6 is labeled `context expansion only`.
- A note between stages 5 and 6 states: `Long may not change Core evidence,
  policies, answerability, or gold behavior`.

## Visual Encoding

- Use restrained grayscale plus two accent colors.
- Use icons only when they remain legible in a two-column figure.
- Do not show model or worker names.
- Do not show task IDs, hashes, version numbers, replacement counts, queue paths,
  or governance states.

## Evidence Sources

- `locked_core_480/cadmr_bench_v28_core_480.jsonl`
- `locked_core_480/core_memories.jsonl`
- `locked_core_480/core_probes.jsonl`
- `locked_core_480/core_action_envelopes.jsonl`
- `locked_core_480/core_pair_groups_72.jsonl`
- `integrated_pilot_18_locked/probe_protocol_v2_1_locked.md`
- authoritative Long-480 manifest: unresolved.

## Readiness

Core stages 1--5 and stage 7 are evidence-ready. Stage 6 is architecturally
specified but final quantitative annotation must wait for a locked Long-480
release.

