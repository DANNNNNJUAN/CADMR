# EVAL-T03 Governance Authorization

Date: 2026-07-31
Authorization: EXPLICIT_REPOSITORY_OWNER_DECISION
Task type: EVALUATOR_FREEZE
Dependencies: EVAL-T02, BENCH-T06

The repository owner authorizes EVAL-T03, after both dependencies are complete,
to create manually specified synthetic CADMR-AE-v1 golden fixtures, validate the
action-envelope and counterpart metrics, run a fixed synthetic end-to-end
integration test, and freeze the evaluator implementation and governing schemas.

The task may not run model inference, call a judge model, expose hidden-test gold
in public fixtures, change metric definitions or dataset semantics, create
experimental results, revise manuscript prose, or authorize experiments. This
authorization does not permit fixtures, tests, checksums, or freeze records to be
created against a missing or incomplete evaluator or benchmark release.
