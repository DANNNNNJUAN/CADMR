# Section 3 Citation Map

## Citation Policy

CADMR-specific task definitions, release facts, annotations, and quality-control
results are supported by repository evidence and do not require external
citations. External citations are used only for explicit comparative or
architectural positioning.

| Reference | Verified key | Local source | Planned use | Status |
|---|---|---|---|---|
| STALE | `stale` | `references/papers/stale.pdf` | Optional brief structural comparison for definition-first benchmark design and premise resistance. | VERIFIED |
| LongMemEval | `longmemeval` | `references/papers/longmemeval.pdf` | Optional support for scalable, multi-session long-term memory histories. | VERIFIED |
| LoCoMo | `locomo` | `references/papers/locomo.pdf` | Optional support for semantically grounded multi-session dialogue construction. | VERIFIED |
| Mem2ActBench | `mem2actbench` | registered local primary source | Optional comparison when explaining memory-supported downstream action. | VERIFIED |
| AMemGym | none | no verified local citation package found | Architectural inspiration only; do not name or cite in Section 3 until verified. | NOT_READY_FOR_DIRECT_ATTRIBUTION |
| LoCoMo-Plus | none | no verified local citation package found | Architectural inspiration only; do not name or cite in Section 3 until verified. | NOT_READY_FOR_DIRECT_ATTRIBUTION |

## Planned Placements

- Section 3.1: no citation required for CADMR's formal task definition.
- Section 3.2: at most one sentence situating long multi-session construction,
  supported by `[@locomo; @longmemeval]` if retained.
- Section 3.3: at most one sentence positioning premise resistance or
  memory-to-action evaluation, supported by `[@stale; @mem2actbench]` if retained.
- Sections 3.4 and 3.5: no external citations required for CADMR's action envelope,
  locked release facts, or repository validation results.

## Readiness Decision

Citation readiness for the frozen blueprint is `READY_WITH_VERIFIED_EXISTING_KEYS`.
No citation or bibliography file needs modification. Direct attribution to
AMemGym or LoCoMo-Plus remains prohibited until verified metadata and a local
primary source are imported through the citation workflow.

