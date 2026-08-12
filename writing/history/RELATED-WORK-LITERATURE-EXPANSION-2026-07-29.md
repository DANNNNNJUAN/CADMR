# Related Work Literature Expansion History

Date: 2026-07-29
Scope: pre-drafting evidence, citation, taxonomy, and comparison-matrix preparation.

## State Context

- The supplied task assumed `RW-T01` was `READY`, but repository state already recorded `RW-T01` as `COMPLETE` and `RW-T02` as `READY`.
- No completed state was reverted.
- No task was started, completed, merged, reviewed, or approved by this literature-preparation work.
- Paper status remains `SECTION_DRAFTING`; Related Work remains `TASK_DRAFTING` because of previously completed RW-T01 work.

## Newly Verified References

- `mem2actbench` — ACL 2026 Long Paper; DOI `10.18653/v1/2026.acl-long.370`.
- `personamem` — COLM 2025; OpenReview `6ox8XZGOqP`.
- `membench` — Findings of ACL 2025; DOI `10.18653/v1/2025.findings-acl.989`.
- `memoryagentbench` — ICLR 2026; OpenReview `DT7JyQC3MR`.
- `minerva_memory` — ICML 2025, PMLR 267:68258--68276.
- `locco` — Findings of ACL 2025; DOI `10.18653/v1/2025.findings-acl.1014`.
- `evermembench` — verified arXiv preprint `2602.01313`; formal KDD proceedings metadata remains unresolved.
- `evo_memory` — verified arXiv preprint `2511.20857`.
- `personalens` — Findings of ACL 2025; DOI `10.18653/v1/2025.findings-acl.927`.
- `evolving_conditional_memory` — COLING 2025, pages 3764--3777.
- `personaagent` — Findings of ACL 2026; DOI `10.18653/v1/2026.findings-acl.1315`.
- `memory_r1` — verified arXiv preprint `2508.19828`.
- `lightmem` — ICLR 2026; OpenReview `dyJ0GWpjJB`.
- `hiagent` — ACL 2025 Long Paper; DOI `10.18653/v1/2025.acl-long.1575`.

Official or author-posted PDFs were stored at `references/papers/<citation_key>.pdf`. OpenReview papers use their matching arXiv PDF where the OpenReview PDF endpoint rejected automated download; publication status and metadata remain grounded in the official OpenReview record.

## Optional-Paper Decisions

- Memory-R1 retained: learned RL-based external-memory operations.
- LightMem retained: explicit online/offline lifecycle and efficiency dimension.
- HiAgent retained: hierarchical in-trial working memory for long-horizon action.

## Positioning Guardrails

- STALE must be acknowledged for invalidated memory, premise resistance, and behavioral adaptation.
- Mem2ActBench must be acknowledged for memory-supported downstream tool action.
- PersonaMem must be acknowledged for evolving profiles and current personalized responses.
- Existing temporal/conflict systems and benchmarks already study update, forgetting, editing, composition, and evolving information.
- No first, only, unique, most-comprehensive, or previously-unexplored claim is supported.

## Unresolved Requests

- `CITE-RW-001`: official KDD proceedings metadata for EverMemBench.
- `CITE-RW-002`: exhaustive support for any exclusivity claim about the joint CADMR dimensions; current wording must remain complementary.
- `CITE-RW-003`: explicit active-constraint handling in PersonaMem; current status `UNCLEAR`.

## Files Changed

- `references/references.bib`
- `references/papers/` (14 PDFs)
- `writing/citation_manifest.yaml`
- `writing/citation_requests.yaml`
- `writing/sections/02_related_work/evidence.md`
- `writing/sections/02_related_work/citations.md`
- `writing/sections/02_related_work/outline.md`
- `writing/sections/02_related_work/related_work_matrix.md`
- this history record

## Scope Integrity

- No Related Work manuscript prose was drafted.
- `RW-T01.md` was not modified.
- The approved Introduction was not modified.
- No scientific code, benchmark logic, evaluator logic, experiments, raw results, claims, or workflow state files were modified.
