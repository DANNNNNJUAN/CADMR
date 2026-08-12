# Risk Register

| ID | Severity | Risk | Consequence | Mitigation |
|---|---|---|---|---|
| R1 | BLOCKING | Treating v26 as approved/canonical | Invalid paper statistics and experiments | Keep SOURCE_SELECTED_NOT_APPROVED until T05S/owner approval |
| R2 | BLOCKING | Flat rubrics used across dimensions | Invalid dimension scores | T05M migration and human alignment review |
| R3 | BLOCKING | No SUSPENDED support | Five-state claims unsupported | 24 genuine cases under approved design |
| R4 | BLOCKING | Protocol remains checksum/count locked to v0.1 | Incomplete or mismatched evaluation | T05P new immutable protocol |
| R5 | MAJOR | 360 surface-only repetitions | Inflated sample size and split leakage | Option B or genuine redesign |
| R6 | MAJOR | NOISE truth_status conflates relevance and validity | Incorrect factor labels | Human review all 240 NOISE annotations |
| R7 | MAJOR | 160 Dim2 partial premises | Weak premise-resistance construct | Complete replacement families |
| R8 | MAJOR | v19 naturalness failure not superseded by equivalent audit | Unverified dialogue quality | New naturalness audit + human review |
| R9 | MAJOR | Automated grounding misses semantic drift | False FULLY_GROUNDED classification | Human review every case; repair on disagreement |
| R10 | MAJOR | Unfrozen judge | Nonreproducible primary metric | T05T immutable configuration |
| R11 | MINOR | Version labels confused with releases | Lineage ambiguity | Manifested release IDs and role registry |
| R12 | MINOR | Old review packets reused | Invalid review claims | Checksum-specific new packet only |
