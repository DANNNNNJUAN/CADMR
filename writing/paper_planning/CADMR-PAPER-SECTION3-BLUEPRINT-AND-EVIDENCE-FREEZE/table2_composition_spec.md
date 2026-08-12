# Table 2 Specification: Locked Core Composition

## Scope

This table reports only checksum-verified Core-480 facts. It must not mix pilot
Long statistics with locked Core statistics.

| Group | Measure | Verified value | Source |
|---|---|---:|---|
| Scale | Core cases | 480 | `release_manifest.yaml` |
| Taxonomy | Categories / cases per category | 6 / 80 | `core_category_ledger.json` |
| Pairing | Counterpart groups | 72 | `core_pair_groups_72.jsonl` |
| Pairing | Paired / unpaired records | 144 / 336 | `core_validation_report.json` |
| Memories | Two / three / four / five memories | 192 / 218 / 70 / 0 | `core_memory_count_ledger.json` |
| Memories | Total memory annotations | 1,318 | `core_memories.jsonl` |
| Probes | Probes per case / total probes | 3 / 1,440 | `core_probes.jsonl` |
| Planning splits | Dev / validation / hidden-test cases | 160 / 160 / 160 | `core_split_ledger.json` |

## Caption Requirement

The caption must say that these are locked Core statistics and that Long-context
session, turn, token, noise, and naturalness statistics are reported only after
an authoritative Long-480 release is locked.

## Exclusions

- no pilot or candidate Long counts;
- no workflow decision counts;
- no replacement-round counts;
- no model-based review counts represented as human review;
- no unverified unique-human-reviewer count.

Status: `READY_FOR_CORE_ONLY`; final combined Core/Long table remains blocked.

