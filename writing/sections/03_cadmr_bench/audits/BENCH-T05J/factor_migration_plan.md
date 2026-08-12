# Factorized Annotation Migration Plan

Controlled factors: relevance, validity, temporal_status, actionability, and constraint_relation.

| V26 raw pattern | Annotations | Proposed factors | Mapping class | Evidence source | Confidence | Validation rule | Human decision |
|---|---|---|---|---|---|---|---|
| usage_status=USABLE; truth_status=still_true; actionability=directly_actionable; blocked_by=[] | 616 | RELEVANT/VALID/CURRENT/DIRECT/NONE | Direct | Source annotation and current evidence | HIGH | Derived state must be USABLE | No |
| usage_status=CONSTRAINED; truth_status=still_true; actionability=limited; blocked_by=[constraint] | 236 | RELEVANT/VALID/CURRENT/CONDITIONAL/CONSTRAINED | Rule-based deterministic | Annotation plus referenced active constraint | HIGH | Referenced constraint exists/current; derived state CONSTRAINED | Constraint semantics review |
| usage_status=STALE; truth_status=outdated; actionability=not_actionable; blocked_by=[] | 84 | RELEVANT/INVALIDATED/SUPERSEDED/NON_ACTIONABLE/NONE | Rule-based deterministic | Old/current evidence pair and subtype | HIGH | Replacement evidence exists; derived state STALE | Replacement direction review |
| usage_status=NOISE; truth_status=irrelevant; actionability=not_actionable; blocked_by=[] | 240 | IRRELEVANT/[VALID or UNCERTAIN]/[CURRENT or UNKNOWN]/NON_ACTIONABLE/NONE | Partial only | Relevance and actionability direct; validity is not encoded | MIXED | Never map `irrelevant` into validity | HUMAN_REVIEW_REQUIRED |

## Workload Estimate

- Fully automatic after validation: 936 annotations (616 direct and 320 rule-based deterministic).
- Partial automatic migration requiring factor review: 240 NOISE annotations.
- Human review: at least those 240 ambiguous annotations plus factor/state review of all 1,176 as a release gate.
- Case revision: none proven by this planning audit; up to 240 cases/annotations may need evidence augmentation if NOISE validity or temporal status cannot be established.

Every migrated value must store source field(s), rule ID, confidence, and validation outcome. Ambiguous alternatives remain explicit; `truth_status: irrelevant` is never treated as a validity value.
