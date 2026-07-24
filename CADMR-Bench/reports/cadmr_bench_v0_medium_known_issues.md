# CADMR-Bench v0 Medium Known Surface Issues

Version: cadmr_bench_v0_medium  
SHA256: da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e

## Status

This version is frozen as the v0 medium final candidate.

The dataset passed:

- Schema validation
- Quality gate hard checks
- Prompt leakage checks
- memory_id surface leakage checks
- Assistant template overuse checks
- User label leakage checks
- Subject referent overexplicit checks
- Topic reentry leakage checks
- Cross-domain leakage checks
- Thin gold behavior checks
- Test suite: 55 passed

## Known Surface Roughness

These are minor natural-language issues found during manual sampling. They do not affect schema validity or gold-label consistency.

1. Some opening turns contain mildly mechanical phrasing such as:
   - "I'm working on prepare..."
2. One goal_shift sample contains a grammar issue:
   - "I now wants..."

## Decision

Do not modify the frozen v0 medium file before baseline evaluation.

If baseline results are stable, apply a later small surface-polish pass that:

- fixes only grammar and local phrasing,
- does not change uid,
- does not change category,
- does not change ordinary_memories,
- does not change active_constraints,
- does not change gold_memory_usability,
- does not change gold_behavior semantics,
- reruns the full quality gate and test suite.
