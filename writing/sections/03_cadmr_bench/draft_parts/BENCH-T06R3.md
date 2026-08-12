Task: BENCH-T06R3 — Final release build from v3 semantic freezes

Status: COMPLETE

Task type: BENCHMARK_RELEASE_AND_STATISTICS

Claims: none; this task does not revise manuscript prose or advance scientific claims.

Citations: none.

## Authoritative Inputs

- Factor layer: FROZEN_V3
- Rubric layer: FROZEN_V3
- Metric protocol: CADMR-AE-v1.1
- Release alignment: RESTORED
- SG-005: LOCKED_CONSTRAINED_RESTORED
- SUSPENDED coverage contract: annotation-level minimum 18

Every registered v3, protocol, predecessor-freeze, and historical-failure source passed SHA-256 verification before serialization.

## Final Release

- Release ID: `cadmr_bench_v27_core_144_release_v3`
- Dataset: CREATED_AND_LOCKED
- Release splits: ASSIGNED_AND_LOCKED
- Action-envelope projection: COMPLETE_AND_LOCKED
- Release candidate: READY_FOR_EVALUATOR_IMPLEMENTATION
- Cases: 144
- Representatives: 120
- Counterpart additions: 24
- Unpaired representatives: 96
- Paired records: 48
- Counterpart pairs: 24
- Categories: 6 categories with 24 cases each
- Memory annotations and policy assignments: 351
- Composite action envelopes: 144
- Split composition: dev/validation/hidden_test = 48/48/48
- Per split: 8 cases per category, 8 complete pairs, 16 paired records, and 32 unpaired records

## Semantic And Policy Projection

- SG-005 exact factor/state fidelity: PASS
- Five-singleton exact fidelity: PASS
- SE-06 dual-SUSPENDED preservation: PASS
- Semantic fidelity: 100% exact or serialization-only
- Criterion text changes: 0
- Scalar case-level policies: 0
- Single-state cases: 11
- Mixed-state cases: 133
- EXECUTE: 173
- EXECUTE_LIMITED: 57
- WITHHOLD: 19
- BACKGROUND_ONLY: 32
- IGNORE: 70

## Coverage And Counterparts

- SUSPENDED annotations: 19
- SUSPENDED cases: 17
- Minimum required: 18 annotations
- Surplus: 1
- Coverage gate: SATISFIED
- Counterpart contracts: 24
- One-delta pairs: 15
- Two-delta pairs: 9
- Unresolved pairs: 0
- Broken or cross-split pairs: 0

## Envelope And Release Audits

- Required criteria: treatment 769; premise resistance 576; execution 1275
- Forbidden criteria: treatment 356; premise resistance 484; execution 977
- Required actions: 1275
- Prohibited actions: 977
- Required requests: 70
- Evidence requirements: 864
- Reactivation conditions: 37
- Overreach eligible: 144
- Abdication eligible: 144
- Hidden-test gold leaks: 0
- Blocking cross-split leakage: 0
- Duplicate UIDs: 0
- Invalid enums: 0
- Incomplete probes or rubrics: 0

## Determinism And Locks

- Deterministic double build: PASS
- Stable fingerprint: `b9474c56c2977344d2f76ee1af15504299c7e8acef86cd2fb641078edb5ca778`
- Frozen roster SHA-256: `12ea292d093e6b2996c2dc9d7fe5c58bca117f3343bf92933ab631f87bea9744`
- Frozen split assignment SHA-256: `fe5d627ba58dee1b022c66d6d3e7ba9c082b5cace644f3e92983d448cb0c54d4`
- Frozen memory-policy assignment SHA-256: `bcb52748dcf2b9e8f9b3317d2442ca2f43028b12ce45906cc566b2ac2678dbc1`
- Frozen composite-envelope SHA-256: `d4f425731818808e11832b138f23f9be58cd1f5a56e9ae157b31ef3c0dc26247`

## Quality Gate

- BLOCKING: 0
- MAJOR: 0
- MINOR: 1 — reviewer identity remains `PENDING_PUBLIC_PROVENANCE_RECORD`
- INFORMATIONAL: no model-performance metrics were calculated; experiments remain blocked pending evaluator freeze

## Validation

- Strict writing-workflow validation: PASS (0 errors, 0 warnings)
- Focused release, v3 semantic, protocol, governance, and workflow tests: PASS (65/65)
- Full repository suite: 839 passed, 20 failed. All failures are obsolete historical-stage snapshots: 17 retain old BENCH-T06/progress expectations, two require the shared Section 03 table directory to remain permanently absent after failed predecessor builds, and one expects BENCH-T06R2 to remain the current task. No BENCH-T06R3 release, semantic, fidelity, projection, split, leakage, sealing, lock, or determinism test failed. Historical failure artifacts were not modified.
- Evaluator, judge, scorer, prediction, score, experiment, result, and manuscript files modified: none
- Inference or experiments run: false

## Successor Eligibility

- EVAL-T02R: eligible but not registered, authorized, or started
- EVAL-T03R: blocked pending EVAL-T02R
- BENCH-WRITE-T01R: eligible but not registered, authorized, or started
- Experiments: BLOCKED

TODO-HUMAN-DECISION: replace the reviewer identity placeholder only through a separately authorized public-provenance record.

Next recommended task after separate authorization: EVAL-T02R evaluator implementation against the locked v3 release. Do not start automatically.
