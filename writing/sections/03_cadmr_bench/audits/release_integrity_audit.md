# CADMR-Bench v0-medium Release Integrity Audit

Audit date: 2026-07-30  
Canonical file: `CADMR-Bench/data/cadmr_medium_final.json`  
SHA-256: `da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e`  
Release decision: **BLOCKED FOR FORMAL EXPERIMENTS**

## Core Counts

- Cases: 60; categories: six with ten cases each.
- Probes: three per case, 180 total.
- Memory annotations: 140: USABLE 70, CONSTRAINED 29, STALE 11, NOISE 30, SUSPENDED 0.
- Canonical quality gate rerun: 0 hard failures, 0 schema errors, and 0 gate warnings.

## Enforcement Map

| Check | Enforcement | Result | Evidence |
|---|---|---|---|
| Canonical SHA-256 | Release lock | MATCH | da1732812bd88575994a7429cfbc0fd4f731e0883608ffbb450f0f3efcc4ac5e |
| Top-level required fields and enums | Schema | PASS | 0 schema errors |
| Case IDs | Quality gate plus release audit | PASS | 60 unique IDs |
| Memory/constraint IDs within cases | Release audit only | PASS | No duplicate IDs |
| Probe completeness | Schema plus release audit | PASS | Exactly dim1/dim2/dim3 in all 60 cases |
| Gold memory coverage and blocked_by references | Schema | PASS | No missing coverage or invalid references |
| Empty/null values and unexpected fields | Release audit only | PASS | None found |
| Session role ordering | Release audit only | PASS | All sessions begin with user and alternate roles |
| Category counts | Quality gate | PASS | Six categories, ten each |
| Near-duplicate semantics | Not enforced | FAIL | 24 same-skeleton pairs have three-view mean similarity >=0.90 |
| Probe/rubric semantic fit | Not enforced | FAIL | Systematic dimension mismatch |

## Decision

Structural integrity passes, but structural passage is insufficient for release approval. Formal experiments are blocked by systematic shared-rubric/probe mismatch, absent premise-bearing dim2 probes, 24 near-duplicate same-skeleton pairs covering 48 cases, and unrecoverable full-history task details in all ten `topic_reentry` cases. No data were repaired during this audit.
