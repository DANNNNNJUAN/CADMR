Task: RW-T04 - CADMR positioning matrix
Status: COMPLETE
Purpose: Identify verified overlap, complementary distinctions, safe positioning claims, and prohibited novelty claims before Related Work merge.
Claim IDs: RW-POS-01; RW-POS-02; RW-POS-03; RW-POS-04; RW-POS-05
Evidence sources:
- writing/sections/02_related_work/draft_parts/RW-T01.md
- writing/sections/02_related_work/draft_parts/RW-T02.md
- writing/sections/02_related_work/draft_parts/RW-T03.md
- writing/sections/02_related_work/related_work_matrix.md
- writing/sections/02_related_work/cadmr_positioning_matrix.md
- writing/sections/02_related_work/evidence.md
- writing/sections/02_related_work/citations.md
- writing/terminology.yaml
- writing/claims.yaml
- writing/citation_manifest.yaml
- references/references.bib
- verified primary PDFs under references/papers/
- CADMR-Bench/README.md
- cadmr/stores.py
- cadmr/usability_judge.py
- cadmr/usability_state.py
- cadmr/pipeline.py
- cadmr/verifier.py
Citation keys: stale; mem2actbench; personamem; memoryagentbench; evermembench; evo_memory; apex_mem; tsm; memory_management_impacts; personaagent; plus the verified system and benchmark keys supporting RW-POS-01 and RW-POS-02
Open issues:
- EverMemBench remains represented by its verified arXiv record.
- Explicit active-constraint handling remains `UNCLEAR` or `PARTIAL` for close comparators unless directly demonstrated.
- Any first, only, sole, or exhaustive joint-evaluation claim remains blocked.

## Analytical Findings

### Closest-Overlap Analysis

- **STALE** has the closest benchmark overlap on invalidation, premise resistance, and downstream adaptation. Its observable outputs are State Resolution, Premise Resistance, and Implicit Policy Adaptation; its task construction centers implicit conflicts. CADMR-Bench covers a broader set of current-usability relations and explicitly evaluates judgment-to-action consistency. Safe wording must credit the overlap and avoid claiming that invalidation or behavior evaluation is absent elsewhere.
- **Mem2ActBench** directly evaluates memory-supported tool selection and parameter grounding from persistent histories. It exposes executable action success and partial retrieval/application evidence, while explicit usability-state resolution and separately represented active constraints remain unclear.
- **PersonaMem** evaluates evolving profiles and current-profile response alignment. It overlaps on state evolution and downstream personalization, but its primary target is profile inference rather than explicit memory authorization under active constraints.
- **MemoryAgentBench** evaluates retrieval, test-time learning, long-range understanding, selective forgetting, and incremental interaction. It overlaps on update and forgetting but organizes evaluation around memory competencies rather than current usability and final behavioral consistency.
- **EverMemBench** evaluates evolving multi-person and multi-group memory, cross-topic interaction, memory awareness, and profile understanding. It provides intermediate-awareness evidence, while explicit active constraints and the full judgment-to-action relationship remain unclear.
- **Evo-Memory** evaluates streaming retrieval, integration, reuse, update, and downstream task outcomes. Its research target is self-evolving experience across task streams, complementary to per-memory current-usability judgment.
- **APEX-MEM** preserves temporal evolution and resolves contradictions at query time. This directly overlaps on state and conflict handling; CADMR additionally exposes current usability and downstream consistency as benchmark dimensions.
- **TSM** retrieves time-valid persistent states and evolves topics and personas. Temporal appropriateness is a component of memory validity and usability, but it is not equivalent to the complete relevance-validity-constraint judgment.
- **How Memory Management Impacts LLM Agents** links memory addition, deletion, quality, and retrieved experience to later execution. It supports the premise that memory management affects behavior without providing explicit current-usability states.
- **PersonaAgent** connects personalized memory and action components and updates personalization from action outcomes. It directly overlaps on memory-to-action integration; explicit usability judgment and active-constraint separation remain unclear.

### Active-Constraint Boundary

The comparator audit supports a positive CADMR description rather than a negative field-wide claim: **CADMR makes active constraints an explicit part of its task and system representation.** Some prior works represent preferences, current profile state, temporal revisions, task requirements, or resource constraints that can influence behavior. The evidence does not justify saying that those systems lack constraint reasoning. For most close comparators, whether constraints are distinct from ordinary memory and whether they override otherwise valid memories as an explicit evaluated construct remains `UNCLEAR` or `PARTIAL`.

### Judgment-to-Action Boundary

Prior work exposes different points between memory and behavior. STALE separates state assessment from premise and policy probes; Mem2ActBench evaluates tool calls; PersonaMem scores current-profile response selection; EverMemBench evaluates memory awareness; Evo-Memory records memory operations and task outcomes; APEX-MEM and TSM produce resolved or temporally filtered context; memory-management studies relate retrieved experience to execution; and PersonaAgent connects memory to personalized action. These outputs must not be equated with one another. CADMR-Bench positively describes its organization by separating intermediate usability judgment from final response behavior and evaluating whether the latter follows the former. Generic baselines need not emit CADMR's internal usage states.

### Safe Claim Decisions

- `RW-POS-01`: `SYNTHESIS`, strong representative support, `YES` to retain with non-exhaustive wording.
- `RW-POS-02`: `SYNTHESIS`, strong representative support, `YES` to retain with explicit overlap acknowledgements.
- `RW-POS-03`: `COMPARATIVE`, safe as positive project description, `YES` to retain without novelty language.
- `RW-POS-04`: `DIRECT` repository-supported description, `YES` to retain without negative comparator inference.
- `RW-POS-05`: `NOVELTY_SENSITIVE`, insufficient support, `BLOCKED`.

### Required Acknowledgements

The later merge must explicitly preserve the verified roles of STALE, Mem2ActBench, PersonaMem, MemoryAgentBench, EverMemBench, Evo-Memory, APEX-MEM, TSM, the memory-management behavior study, and PersonaAgent. The complete wording and evidence notes are recorded in `cadmr_positioning_matrix.md`.

### Merge-Plan Decision

RW-T05 should retain three visible subsections. Section 2.1 should synthesize lifecycle, structure, reflection, personalization, and temporal/conflict systems; Section 2.2 should synthesize benchmark capabilities and observable outputs; Section 2.3 should synthesize memory quality, personalization, downstream action, and final CADMR positioning. Repeated per-paper descriptions and duplicate CADMR transitions should be compressed. The target is 1,520-1,870 words before venue-specific compression. No merge was performed in RW-T04.

## Human Decisions Required

- Approve or revise the five-entry safe positioning claim registry before RW-T05 merge.
- Decide whether PersonaAgent appears primarily in Section 2.3, as recommended, rather than receiving repeated detail in Section 2.1.
- Confirm that all first/only/sole joint-evaluation wording remains prohibited.
- Decide during merge whether the final CADMR positioning paragraph belongs entirely in Section 2.3 or is split between Sections 2.2 and 2.3.

## Review Issues

- BLOCKING: `RW-POS-05` and equivalent absolute novelty claims.
- MAJOR: unsupported absence claims concerning prior temporal, conflict, behavior, action, update, forgetting, profile, or invalidation capabilities.
- MAJOR: converting `UNCLEAR` active-constraint evidence into `NO`.
- MINOR: duplicate judgment-to-action positioning across RW-T02 and RW-T03.
- STYLE: full comparison matrices should remain internal rather than becoming manuscript table narration.

## Self-Review

- Primary-source grounding: PASS.
- Close-comparator coverage: PASS; all ten required works are analyzed.
- Active-constraint audit: PASS; no unsupported negative conclusion.
- Judgment-to-action audit: PASS; intermediate assessment, response, tool action, state/profile selection, and consistency are distinguished.
- Safe claim registry: PASS; candidate claims A-E are assessed and claim E is blocked.
- Merge planning: PASS; three subsections and a 1,520-1,870-word target are recorded.
- Scope: PASS; no prior draft revised, no merge, approval, experiment, code change, result change, bibliography edit, or RW-T05 work.

## Questions for ChatGPT

1. Are any `YES` or `PARTIAL` cells broader than their primary-source evidence notes support?
2. Does the STALE comparison preserve its strong overlap without collapsing it into CADMR-Bench?
3. Is `RW-POS-03` sufficiently restrained as a positive project description rather than a novelty claim?
4. Are all active-constraint comparisons correctly left `UNCLEAR` or `PARTIAL` where evidence is incomplete?
5. Does the judgment-to-action audit avoid equating tool success, answer accuracy, profile alignment, and usability resolution?
6. Should PersonaAgent remain primarily in Section 2.3 during merge?
7. Is the proposed 1,520-1,870-word three-subsection merge plan appropriately balanced?

## Next Recommended Task

RW-T05 - Merge Related Work, after explicit human instruction and workflow dependency verification.

## CITATION REQUESTS — SEND TO CHATGPT

No new citation request is required. The unresolved EverMemBench formal-venue question remains non-blocking because the verified arXiv record is used. Absolute novelty claims remain blocked rather than converted into citation requests, and unclear active-constraint comparisons remain narrowed.
