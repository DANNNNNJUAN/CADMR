# BENCH-T03 Canonical Release Lock

Date: 2026-07-30
Task: BENCH-T03
Decision status: WORKING PAPER RELEASE LOCK

## Locked Artifact

- Path: CADMR-Bench/data/cadmr_medium_final.json
- Release identifier: cadmr_bench_v0_medium
- SHA-256: da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e
- Size: 289,970 bytes
- Cases: 60
- Categories: six, ten cases each
- Probes: three per case
- Git commit: unavailable
- Schema version: not declared

## Basis

The README names cadmr_medium_final.json as the output of the one-command final builder and as the input to the standalone quality check. The stored final build and quality reports cover 60 balanced cases with no recorded hard failure, schema error, or warning. The artifact is byte-identical to cadmr_bench_v0_medium.json, whose frozen manifest records the same checksum and the release identifier cadmr_bench_v0_medium.

The 208-case formal_T2_MAIN.cadmr_bench.json file is a separate stale-only external conversion and is not the six-category canonical release. Raw, naturalized, hard-negative, candidate, and other versioned files remain noncanonical unless a later explicit human decision replaces this lock.

## Open Provenance Issues

- No repository Git commit is available in this workspace.
- No benchmark schema version is declared.
- Complete human semantic-review provenance is not documented.
- SUSPENDED has zero instances in the locked release.

This record does not approve the section, designate empirical result sources, or make the paper submission-ready.
