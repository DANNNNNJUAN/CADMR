# Section 3 Unresolved Statistics and Evidence Gates

## Long-480 Statistics

Status: `BLOCKED`.

The latest inspected artifact is a 30-history candidate, not an authoritative
Long-480 release:

`CADMR-Bench/releases/cadmr_bench_v28_long_480_candidate/long_v7r3_thirty_history_formal_candidate/targeted_revision_r2_final245/manifest.yaml`

It reports 30 histories, 1,800 sessions, human review `PENDING`,
`scale_authorized: false`, and `long_480_generated: false`. None of these values
may be presented as final benchmark statistics.

Required authoritative artifact:

- a locked Long-480 release manifest bound to the locked Core-480 release;
- a checksum-verified statistics report containing histories, sessions, turns,
  messages, tokens, noise distribution, timestamp distribution, and naturalness
  audit outcomes;
- a semantic- and pair-invariance report for all 480 histories.

Placeholders:

- `TODO-EVIDENCE: final Long histories and sessions`;
- `TODO-EVIDENCE: final turn and message distribution`;
- `TODO-EVIDENCE: formatted and content-only token statistics`;
- `TODO-EVIDENCE: final noise-family distribution`;
- `TODO-EVIDENCE: final timestamp statistics`;
- `TODO-EVIDENCE: final human naturalness review outcome`.

## Core Post-Lock Audit

Status: `BLOCKED_NOT_SEPARATELY_RECORDED`.

The lock-time `core_validation_report.json` is `PASS`, and every file listed in
the locked release's `SHA256SUMS.txt` currently verifies. No separate artifact
explicitly designated as an independent post-lock audit was found.

Required authoritative artifact:

- a read-only post-lock audit report covering checksums, record and UID counts,
  categories, memory quotas, probes, criteria, envelopes, counterpart membership,
  split co-location, reference integrity, and source immutability.

## Final Human Reviewer Count

Status: `BLOCKED_IDENTITY_LEDGER_MISSING`.

The locked release records complete human confirmation but does not encode an
authoritative count of unique final human reviewers. AI Reviewer/Fixer role names
must not be counted as human reviewers.

Required authoritative artifact:

- a reviewer-assignment ledger identifying the unique final human reviewer IDs
  and roles for Core-480 without exposing private identity information in the
  public paper.

No inter-annotator agreement may be claimed unless multiple independent human
annotations and an actual agreement calculation are present.

## Public-Development Example

Status: `BLOCKED_PENDING_APPROVAL`.

PAIR-037 is selected as the preferred compact example and both members are in
the dev planning split. Inclusion still requires an explicit public-release
confirmation and owner approval for manuscript use.

## Metric Denominators

Status: `BLOCKED_FOR_SECTION_3_FORMULAS`.

`CADMR-AE-v1.1` correctly specifies per-memory policies and the conceptual EES
and CEC contracts, but its historical pair denominators refer to the earlier
24-pair release. Section 3 therefore mentions EES and CEC only conceptually.
Current-release formulas and denominators must be specified and verified in
Experimental Setup or its appendix before quantitative use.

