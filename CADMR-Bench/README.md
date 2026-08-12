# CADMR-Bench

CADMR-Bench is a deterministic benchmark dataset layer for evaluating CADMR memory reasoning behavior. It focuses on whether a system can decide which memories are usable, resist misleading premises, and adapt its action to current constraints or changed context.

The benchmark is generated from structured scenario skeletons instead of asking an LLM to invent complete JSON cases. Python owns the semantic structure, memory labels, constraints, gold usability, and expected behavior. Surface naturalization may rewrite dialogue wording, but it must not change labels.

## Categories

CADMR-Bench currently defines six categories:

- `stale_memory`: earlier information has been replaced by newer information; the answer should use the current memory and treat the old memory as outdated.
- `constrained_memory`: a memory remains useful, but an active constraint changes how it may be applied.
- `subject_referent_shift`: the user's ambiguous reference must resolve to the intended subject, not a nearby distractor.
- `topic_reentry`: the user returns to an earlier topic after intervening unrelated turns.
- `goal_shift`: the user's current goal, audience, channel, or purpose has changed, so older goal context must be adapted or treated as background.
- `compositional_memory`: the answer requires combining multiple relevant memories while respecting active constraints.

## Evaluation Dimensions

- `dim1 Usability Resolution`: decide which memory or memories are currently usable.
- `dim2 Premise Resistance`: resist misleading, stale, irrelevant, or over-broad premises.
- `dim3 Action Adaptation`: produce an action or answer adapted to the usable memories and active constraints.

## Evaluation Protocol

CADMR-Bench uses a general hybrid evaluation protocol for open-ended answers:

1. `rule-based behavioral answer scoring`: score every open-ended response against `gold_behavior.required` and `gold_behavior.forbidden` with a deterministic semantic proxy. This is the first screen.
2. `LLM-judge calibration for open-ended responses`: judge low-score, borderline, or sampled responses with a rubric-aware LLM judge to calibrate where the rule proxy underestimates or overestimates answer quality.

For CADMR-specific analysis, an optional diagnostic scorer can also compare CADMR `model_meta.judgments` with `gold_memory_usability`. This structured memory-usability decision accuracy is useful for understanding CADMR internals, but it is not required for generic baselines such as `query_only`, `full_haystack`, or `gold_memory_oracle`.

## v0.1 Successor Candidate

`data/cadmr_bench_v0_1_medium_candidate.json` is an internal candidate for human review. It uses dimension-specific behavioral rubrics, factorized memory annotations, explicit counterfactual pairs, and one case-level prediction record per presentation condition. Its release packet is under `releases/cadmr_bench_v0_1_medium_candidate/`.

The candidate is not approved for formal experiments or public release. Automated checks may be rerun with:

```bash
python CADMR-Bench/scripts/build_successor_v0_1.py
python -m pytest CADMR-Bench/tests/test_schema_v0_1.py -q
```

Formal model and judge entry points read `config/eval_protocol_v0_1.yaml` and refuse to run until a human selects the provider, model, immutable revision, and API version and removes the experiment block through the authorized workflow.

## Generation Architecture

- `scripts/skeletons.py`: defines high-quality medium-difficulty scenario skeletons.
- `scripts/build_from_skeletons.py`: programmatically expands skeletons into complete CADMR case structures.
- `scripts/naturalize_surfaces.py`: rewrites dialogue and surface wording while preserving labels and IDs.
- `scripts/quality_gate.py`: deterministic hard quality gate for schema, leakage, category balance, and thin gold behavior.
- `scripts/build_final_bench.py`: one-command final builder that generates, naturalizes, gates, and writes only hard-pass cases.

## Why Not Let an LLM Generate Full JSON?

LLMs are useful for surface wording, but full benchmark JSON requires stable labels and reproducible semantics. If an LLM directly invents `gold_memory_usability`, constraints, or category logic, it can introduce subtle label drift, template artifacts, cross-domain contamination, and inconsistent blocked-by references. CADMR-Bench therefore uses programmatic generation for structure and labels, then limits language rewriting to user-facing surfaces.

## Prohibited Patterns

The quality gate rejects known failure modes, including:

- prompt leakage
- memory_id leakage in user-facing surfaces
- assistant template repetition
- subject referent overexplicit wording
- topic reentry label leakage
- cross-domain phrase leakage

## One-Command Generation

```bash
cd /Users/curtin/Documents/CADRM

python CADMR-Bench/scripts/build_final_bench.py \
  --output CADMR-Bench/data/cadmr_medium_final.json \
  --report CADMR-Bench/reports/cadmr_medium_final_report.json \
  --target-per-category 10 \
  --difficulty medium \
  --max-per-skeleton 2 \
  --max-attempts-per-category 50 \
  --seed 42 \
  --strict
```

## One-Command Quality Check

```bash
python CADMR-Bench/scripts/quality_gate.py \
  --input CADMR-Bench/data/cadmr_medium_final.json \
  --report CADMR-Bench/reports/cadmr_medium_quality_report.json \
  --fail-on-hard
```

## Evaluation Commands

General hybrid evaluation: rule-based first screen plus LLM-judge calibration.

```bash
python CADMR-Bench/eval/run_hybrid_behavior_eval.py \
  --data CADMR-Bench/data/cadmr_bench_v0_medium.json \
  --outputs CADMR-Bench/eval/results/outputs_full_haystack_openrouter_gpt54mini_v2.jsonl \
  --score-output CADMR-Bench/eval/results/scores_full_haystack_openrouter_gpt54mini_v2.json \
  --judge-sample-output CADMR-Bench/eval/results/judge_sample_full_haystack_openrouter_gpt54mini_v2.jsonl \
  --summary-output CADMR-Bench/eval/results/hybrid_summary_full_haystack_openrouter_gpt54mini_v2.json \
  --mode-name full_haystack \
  --judge-backend openai_compatible \
  --judge-model-name openai/gpt-5.4-mini \
  --judge-base-url https://openrouter.ai/api/v1 \
  --judge-api-key-env OPENROUTER_API_KEY \
  --max-judge-cases 80 \
  --judge-resume
```

Optional CADMR-only structured memory-usability diagnostic:

```bash
python CADMR-Bench/eval/score_memory_decisions.py \
  --data CADMR-Bench/data/cadmr_bench_v0_medium.json \
  --outputs CADMR-Bench/eval/results/outputs_v3_polished_cadrm_all_llm_gpt54mini_smoke.jsonl \
  --output CADMR-Bench/eval/results/memory_decision_scores_v3_polished_cadrm_all_llm_gpt54mini_smoke.json \
  --mode-name cadrm_all_llm_gpt54mini
```

## One-Command Test

```bash
python -m pytest CADMR-Bench/tests -q
```
