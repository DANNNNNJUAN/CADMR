# BENCH-T05G Governance Authorization

Date: 2026-07-30
Task: BENCH-T05G
Authorized task: BENCH-T05I
Authorization status: APPROVED BY REPOSITORY OWNER

## Repository-Owner Decision

The repository owner authorizes BENCH-T05I to implement a successor
CADMR-Bench candidate release, including necessary changes to benchmark
schemas, skeletons, builders, naturalization, quality gates, prompt builders,
response scorers, structured-decision scorers, evaluation configuration,
tests, and candidate release artifacts.

## Authorization Boundary

This authorization is limited to task `BENCH-T05I`, task type
`BENCHMARK_REMEDIATION`, and the successor-candidate remediation requirements
recorded in `BENCH-T05` and `BENCH-T05I`.

The authorization does not permit modification of the frozen v0-medium
artifact, approved manuscript prose, existing scientific results, verified
bibliography metadata, or unrelated scientific code. It does not permit model
inference, formal experiments, automatic human-review completion, final-release
approval, experiment approval, or execution of `BENCH-T06`.

## Frozen Release

- Release ID: `cadmr_bench_v0_medium`
- Path: `CADMR-Bench/data/cadmr_medium_final.json`
- SHA-256: `da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e`

## Successor Candidate

- Provisional release ID: `cadmr_bench_v0_1_medium_candidate`
- Provisional schema: `cadmr_bench_schema_v0_1`
- Path: `CADMR-Bench/data/cadmr_bench_v0_1_medium_candidate.json`
- Required status after automated remediation: `CANDIDATE_READY_FOR_HUMAN_REVIEW`
- Human review: `PENDING`
- Experiment approval: `BLOCKED`

Future benchmark-remediation tasks require separate explicit repository-owner
authorization.
