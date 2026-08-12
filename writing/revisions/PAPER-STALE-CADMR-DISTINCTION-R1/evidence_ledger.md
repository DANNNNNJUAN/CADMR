# STALE-CADMR Comparison Evidence Ledger

Status: VERIFIED SOURCE; HUMAN ADOPTION PENDING

Primary source: Chao et al., *STALE: Can LLM Agents Know When Their Memories
Are No Longer Valid?*, arXiv:2605.06527v1, registered as `[@stale]`.

| Comparison claim | STALE evidence | CADMR evidence | Assessment |
|---|---|---|---|
| Three-probe progression | STALE Section 3.5 defines SR, PR, and IPA | CADMR-Bench Section 3.2 defines Treatment, Premise, and Execution | DIRECT |
| One implicit-conflict pair | STALE Sections 3.2-3.4 define old memory and later observation; Limitations states that each instance contains one conflict pair | CADMR Section 3.1 defines a set of memories and constraints | DIRECT |
| Co-referential and propagated conflict | STALE Section 3.3 defines Type I and Type II | Used only to characterize STALE | DIRECT |
| Separate active constraints | STALE's released task centers on latent-state invalidation rather than a separately scored active-constraint store | CADMR Sections 3.1 and 4.2 define separate memory and constraint representations | BOUNDED SYNTHESIS |
| Per-memory behavioral policies | Not part of STALE's released benchmark target | CADMR Section 3.1 defines five policies for every memory | DIRECT |
| Counterpart contracts | Not part of STALE's stated benchmark construction or evaluation contract | CADMR Section 3.1 and Appendix B define principal interventions, deltas, and invariants | DIRECT |

Boundary: the comparison must not state that STALE lacks long context,
behavioral adaptation, adversarial probing, or implicit reasoning. It must also
not claim that CADMR invented the three-stage probing pattern.

