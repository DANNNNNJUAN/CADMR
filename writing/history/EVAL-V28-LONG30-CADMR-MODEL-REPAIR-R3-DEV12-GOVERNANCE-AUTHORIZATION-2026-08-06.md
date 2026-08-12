# EVAL-V28-LONG30-CADMR-MODEL-REPAIR-R3-DEV12 Governance Authorization

- Authorization date: `2026-08-06`
- Direct repository-owner authorization: confirmed in the current conversation
- Locked Long-30 SHA-256: `e6a9b284e988d2aba16ade021b8c18ee856b234c029bdc6d7b104481cb61208e`
- Locked Core-480 SHA-256: `4346715b9d04acbb589a3c8cdc5f6fb10908eb6786fc8f1a0d7abe10a24883f7`
- Development scope: six Long-30 counterpart pairs, 12 histories, 36 probes
- Authorized model endpoint: OpenRouter `openai/gpt-5.4-mini`

The repository owner explicitly authorizes
`EVAL-V28-LONG30-CADMR-MODEL-REPAIR-R3-DEV12` to implement a distinct,
task-local CADMR model repair and a distinct `CADMR-AE-v1.2-candidate`. The task
may transmit only the 12 selected histories' model-visible prompts to OpenRouter.
It may use scorer-only fields only after inference for evaluation.

The locked dataset, frozen `CADMR-AE-v1.1` evaluator, existing results, and
manuscript prose remain immutable. The task may not infer human approval, run the
remaining 18 Long-30 histories, generate Long-480, overwrite historical outputs,
or tune scoring rules to force a desired numerical separation.
