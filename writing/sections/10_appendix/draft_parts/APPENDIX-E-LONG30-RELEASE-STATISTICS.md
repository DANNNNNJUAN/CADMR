# Appendix E. Long-30 Release Composition and Validation

Status: WORKING-DRAFT APPROVED — FINAL APPROVAL PENDING

## E.1 Release Composition

The locked Long-30 release contains 30 histories and 1,800 sessions, with five histories from each of the six construction categories. Each history contains 60 chronologically ordered sessions and three probes, yielding 90 probe instances. Six counterpart groups contribute 12 paired histories, while 18 histories are intrinsically unpaired. The histories contain 79 canonical memory assignments: 16 histories have two memories, nine have three, and five have four. The assignments span all five usage states: 34 `USABLE`, 12 `CONSTRAINED`, eight `SUSPENDED`, 14 `STALE`, and 11 `NOISE`.

| Measure | Value |
|---|---:|
| Histories | 30 |
| Categories / histories per category | 6 / 5 |
| Sessions per history / total | 60 / 1,800 |
| Total messages | 3,960 |
| Two- / four- / six-message sessions | 1,646 / 128 / 26 |
| Counterpart groups | 6 |
| Paired / unpaired histories | 12 / 18 |
| Two- / three- / four-memory histories | 16 / 9 / 5 |
| Memory assignments | 79 |
| Probes per history / total | 3 / 90 |

## E.2 Dialogue Structure

The session chronology is intentionally sparse in decision-relevant events. It includes 111 target-evidence sessions, 18 context updates, six reactivation or exception sessions, 124 semantic distractors, 80 policy distractors, and 1,461 irrelevant-noise sessions. This distribution places the usability decision inside extended interaction rather than presenting all evidence contiguously. Irrelevant sessions provide conversational distance and surface diversity under a strict non-persistence contract, while evidence-bearing sessions preserve the ordering required by the semantic source.

## E.3 Human Review and Lock Validation

The final lock reports 15 passing gates covering authority hashes, complete human decisions, pair atomicity, the 55-entry surface-change registry, byte-identical promotion, history and session counts, semantic and evidence invariance, timestamp structure, metadata consistency, unsupported defaults, counterpart invariance, cross-history repetition, the preregistered pair-atomic surface classifier, and source immutability. The final surface review covered the 18 affected histories, with all 18 decisions completed before locking; the promoted dataset is byte-identical to the human-confirmed candidate. The maximum pair-atomic surface-classifier balanced accuracy was 0.683684, below the preregistered ceiling of 0.75. These checks establish dataset integrity, not model performance.

## E.4 Reporting Boundary

These release statistics and lock checks characterize the benchmark artifact. Experimental metrics, model outputs, and performance comparisons are reported separately and are not inferred from the construction audits above.

## CITATION REQUESTS — SEND TO CHATGPT

None. This appendix uses checksum-bound repository evidence and does not introduce a literature-dependent claim.
