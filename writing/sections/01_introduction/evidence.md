# Evidence

## Repository facts
- `CADMR-Bench/README.md` defines CADMR-Bench as a deterministic benchmark dataset layer for CADMR memory reasoning behavior.
- `CADMR-Bench/README.md` defines six benchmark categories: `stale_memory`, `constrained_memory`, `subject_referent_shift`, `topic_reentry`, `goal_shift`, and `compositional_memory`.
- `CADMR-Bench/README.md` defines three evaluation dimensions: `dim1 Usability Resolution`, `dim2 Premise Resistance`, and `dim3 Action Adaptation`.
- `STALE/README.md` describes a local STALE generation pipeline for old user states, updated states that implicitly invalidate them, probing questions, chat sessions, evidence records, and haystack-session files.
- `cadmr/schemas.py` defines factorized memory-usability attributes: evidence support, validity, relevance, permission, actionability, and temporal status.
- `cadmr/usability_state.py` derives five usage statuses: `USABLE`, `CONSTRAINED`, `SUSPENDED`, `STALE`, and `NOISE`.
- `cadmr/pipeline.py` retrieves memories and constraints, judges usability, reconstructs goals, generates an answer, verifies the answer, and may revise when verification detects relevant issues.
- `cadmr/answer_generator.py` changes generated answer structure depending on whether judgments are usable, constrained, stale, suspended, or noise.
- `cadmr/verifier.py` checks answer consistency with structured CADMR judgments and supports violation types such as `constraint_violation`, `stale_memory_use`, `noise_use`, `generic_or_vague`, and `composition_incomplete`.

## Result sources
- No authoritative result IDs are available in `writing/results_manifest.yaml`.
- Existing result files under `CADMR-Bench/eval/results/` remain candidate files only; none are designated paper-authoritative by the human researcher.

## Dataset statistics
- CADMR-Bench categories and dimensions are documented in `CADMR-Bench/README.md`.
- TODO-EVIDENCE: paper-ready dataset counts, split definitions, and exclusion policies need authoritative source designation before numeric claims.

## Missing evidence
- TODO-EVIDENCE: approved research questions.
- TODO-EVIDENCE: approved hypotheses.
- TODO-EVIDENCE: approved baselines and metrics.
- TODO-EVIDENCE: authoritative formal result files.
- TODO-EVIDENCE: paper-ready dataset statistics.

## Conflicts
None recorded.

## Human decisions
- TODO-HUMAN-DECISION: decide which evidence is paper-authoritative.
- TODO-HUMAN-DECISION: approve or revise the proposed Introduction research gap.
- TODO-HUMAN-DECISION: approve which claims may be introduced before results are finalized.
