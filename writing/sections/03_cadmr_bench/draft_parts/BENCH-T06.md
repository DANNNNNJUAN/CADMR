Task: BENCH-T06 - Final 144-case dataset assembly with CADMR-AE-v1 evaluation contracts and statistics integration
Status: REVISION_REQUIRED
Task type: BENCHMARK_RELEASE
Dependencies: BENCH-T05O, EVAL-T01
Claims used: None. This is a deterministic benchmark-release task.
Evidence sources: Frozen factor-layer manifest, frozen rubric-layer manifest, human-confirmed final dimension/rubric artifacts, frozen counterpart audit, and CADMR-AE-v1 protocol files.
Citation status: NOT_APPLICABLE
TODO markers: TODO-HUMAN-DECISION - define or explicitly annotate the single response-governing case-level policy mode for mixed-state multi-memory cases without inferring a priority rule.

## REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

### 1. Workflow Status

- BENCH-T06: `REVISION_REQUIRED`
- Final dataset: `NOT_CREATED`
- Release splits: `NOT_ASSIGNED`
- Action-envelope projection: `REVISION_REQUIRED`
- Factor layer: `FROZEN`
- Rubric layer: `FROZEN`
- Experiment approval: `BLOCKED`
- Experiments run: `false`
- Evaluator/scorer modified: `false`
- Model inference or prediction generation: `false`

### 2. Execution Result

The authorized builder verified the complete frozen-input chain and the planned
144-case composition before action-envelope projection. Construction then stopped
at the mandatory CADMR-AE-v1 mapping gate. Of 144 cases, 10 contain one distinct
frozen usage state and map deterministically; 134 contain multiple distinct frozen
usage states. EVAL-T01 requires one response-governing policy mode per case but
does not identify a case-level governing state for these records, and it prohibits
majority voting, numeric priority, or an inferred restriction hierarchy.

Required gate: deterministic mappings `144/144`, semantic changes `0`, unresolved
issues `0`. Observed gate: deterministic mappings `10/144`, semantic changes `0`,
unresolved issues `134`. The required action is `STOP_DATASET_CONSTRUCTION`.

### 3. Verified Inputs

All 9 directly protected inputs matched their registered SHA-256 values. All 46
artifacts referenced by the factor freeze, rubric freeze, and final rubric
implementation manifests also matched their registered checksums. No frozen file
or locked human-review return was modified.

Key protected hashes:

- Factor freeze manifest: `21b1ad6c7bf11e31cb3abf481cd762de887d61ab233d8a322c198701a3ed238d`
- Rubric freeze manifest: `d9a3a06eae2e981e89ae4397685a04d25adf2c276439fa8a28286ca94b0df597`
- Final rubric implementation manifest: `9e0eb25e8fdbd08bd38295e38d76dc3c1081f4cb1aa942c0aa83ded2a33473d7`
- Final 144-case dimension plans: `cfa24fb28a0f54ce92000bce59d9399052e5fd6298d8e5a224d6ecbbddae52e9`
- CADMR-AE-v1 dataset contract: `d7f68bf293eadafde7e4d0e92e04e6f7e87bd3baff36250c1d45d91d1efb3452`
- CADMR-AE-v1 metric specification: `9b3aefce460b3f30e3476423fbb6ca285f61e6aea3566c5878f2148a80a90de1`

### 4. Composition Preflight

- Total cases: `144`
- Cases per category: `24` for each of six categories
- Unpaired representatives: `96`
- Paired source records: `24`
- Paired target records: `24`
- Counterpart pairs: `24`
- Composition preflight: `PASS`

No split assignment was attempted after the mapping failure.

### 5. Mapping Issue

Issue type: `AMBIGUOUS_MIXED_STATE_POLICY_MODE` for 134 cases. The complete
case-by-case queue records every UID, distinct frozen usage states, candidate
policy modes, exact source paths, and blocking reason in
`CADMR-Bench/releases/cadmr_bench_v27_core_144/build_audits/mapping_issue_queue.json`.

Observed frozen-state combinations include `CONSTRAINED+USABLE`, `NOISE+USABLE`,
`STALE+USABLE`, `SUSPENDED+USABLE`, and other mixed combinations. Selecting one
mode from these combinations would add a semantic rule not frozen by EVAL-T01.

### 6. Files Created

- `CADMR-Bench/scripts/build_cadmr_bench_v27_release.py`
- `CADMR-Bench/releases/cadmr_bench_v27_core_144/release_status.yaml`
- `CADMR-Bench/releases/cadmr_bench_v27_core_144/build_audits/input_checksum_audit.json`
- `CADMR-Bench/releases/cadmr_bench_v27_core_144/build_audits/composition_preflight.json`
- `CADMR-Bench/releases/cadmr_bench_v27_core_144/build_audits/mapping_issue_queue.json`
- `CADMR-Bench/releases/cadmr_bench_v27_core_144/build_audits/action_envelope_projection_audit.json`
- `tests/test_bench_t06_release_build.py`
- `writing/history/BENCH-T06-GOVERNANCE-AUTHORIZATION-2026-07-31.md`
- This task record and the workflow-governance registration files.

### 7. Stable Output Checksums

The builder was run twice. These semantic artifacts were byte-identical across
both runs:

- Action-envelope projection audit: `531887ec8e9eec4d3fed59c30ba7b4fa47a76cf6aad5001e2d6c91bddeeba98b`
- Composition preflight: `ed8a3ed4b4cff3003066a9bbd92aeb6caed0e9916938f41d5733434871614e8a`
- Input checksum audit: `7f302a49f26f53e22b3bc6b5bbba72bc9525a0ef39095f6b9cc0e16f18fc5412`
- Mapping issue queue: `13eef2fc3986ea412efa1a29a5e6ca460906cd98197db8355390255e3cbce1b5`
- Release status: `3a15d6313c7552d06f23549cc36ff246fdac9530e19fb0ce3840a4ab519ae5a2`

### 8. Outputs Intentionally Not Created

No internal or public dataset JSON/JSONL, hidden-test gold, release split CSV,
schema export, final statistics, Section 03 CSV table source, or LaTeX table
fragment was created. This is required by the fail-closed mapping rule and avoids
representing an ambiguous projection as a locked release.

### 9. Human Decision Required

TODO-HUMAN-DECISION: revise the evaluation protocol or frozen case contract so
every multi-memory case has one explicitly authorized response-governing policy
mode. A safe resolution would require an explicit case-level annotation or an
explicitly human-approved deterministic aggregation rule. BENCH-T06 must not choose
between these scientific options.

### 10. Next Recommended Task

Register a narrowly scoped EVAL-T01 revision or successor evaluation-design task
to resolve the case-level mixed-state policy-mode contract. After that contract is
human-approved and frozen, return BENCH-T06 to `IN_PROGRESS` and rerun the release
builder. Do not start evaluator implementation or experiments.

### 11. Validation and Paper State

- Strict workflow validation: `PASS`, `0 errors`, `0 warnings`.
- Focused frozen-layer, evaluation-design, release-governance, workflow, and
  state-machine regression tests: `112 passed`.
- Paper status: `SECTION_DRAFTING`.
- Paper progress: `21.083%`.
- Section 03 status: `REVISION_REQUIRED`.
- BENCH-T07 remains dependency-blocked because BENCH-T06 is not complete.
- No authoritative model result was created or registered.
