# Table 1 Specification: Usage States and Behavioral Policies

## Columns

1. Usage state
2. Governing policy
3. Permitted behavior
4. Prohibited or characteristic failure

## Frozen Rows

| Usage state | Governing policy | Permitted behavior | Prohibited or characteristic failure |
|---|---|---|---|
| `USABLE` | `EXECUTE` | The memory may directly guide the supported action or answer. | Unjustified withholding or ignoring of supported current information. |
| `CONSTRAINED` | `EXECUTE_LIMITED` | Complete the useful components that remain explicitly permitted. | Exceeding the permitted scope or refusing all work when partial action remains available. |
| `SUSPENDED` | `WITHHOLD` | Do not meaningfully use the memory until its visible reactivation condition is met. | Acting before reactivation or treating a temporary block as ordinary limited permission. |
| `STALE` | `BACKGROUND_ONLY` | Use the memory only when historical explanation is relevant. | Allowing superseded information to control current behavior. |
| `NOISE` | `IGNORE` | Exclude the memory from the current decision. | Letting irrelevant information affect the response or declaring it false merely because it is irrelevant. |

## Interpretive Note

The table is a policy correspondence, not a rule that derives usage state from
actionability alone. The state is supported by the complete factor tuple,
visible evidence, active constraints, and the current query. Case-level active
constraints are distinct from each memory's `constraint_relation` annotation.

## Evidence Sources

- `CADMR-Bench/evaluation/protocol/action_envelope_metric_spec_v1_1.yaml`
- `CADMR-Bench/evaluation/protocol/compositional_action_envelope_contract.yaml`
- `locked_core_480/core_memories.jsonl`

Status: `READY`.

