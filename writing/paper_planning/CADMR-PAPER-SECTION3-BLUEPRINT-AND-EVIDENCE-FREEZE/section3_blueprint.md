# Section 3 Blueprint and Evidence Freeze

Task: `CADMR-PAPER-SECTION3-BLUEPRINT-AND-EVIDENCE-FREEZE`

Status: architecture frozen; final drafting blocked by explicit evidence gates.

This package plans Section 3 without replacing or revising manuscript prose. The
main paper explains the scientific construct and benchmark design. The appendix
contains full specifications, protocols, and statistics. Workflow history and
case-level governance remain repository provenance only.

## Scientific Narrative

The section follows a definition-first sequence:

1. define memory usability as a query- and constraint-conditioned property;
2. define the five factors, five usage states, and per-memory policies;
3. describe scenario construction and the Core-to-Long relationship;
4. explain the three probes and controlled counterpart methodology;
5. define the compositional action envelope and observable failure directions;
6. close with verified composition facts and concise validation evidence.

The section must not become a release chronology. Task IDs, queue paths,
replacement rounds, checksums, and rejected-version history do not belong in the
paper narrative.

## 3.1 Task Formulation and Memory Usability

Target: four paragraphs plus Table 1.

- P1 states that memory presence does not imply current behavioral usability and
  introduces `x = (H, M, q, E, C)`, where `H` is visible history, `M` is the set
  of canonical memories, `q` is the current query, `E` is case-visible evidence,
  and `C` is the set of active case-visible constraints.
- P2 defines relevance, validity, temporal status, actionability, and constraint
  relation in one sentence each. It distinguishes case-level `C` from the
  per-memory `constraint_relation` annotation.
- P3 defines `USABLE`, `CONSTRAINED`, `SUSPENDED`, `STALE`, and `NOISE` and their
  policies. The usage state is supported by the complete factor tuple, visible
  evidence, active constraints, and query; it is not derived from actionability
  alone.
- P4 explains per-memory composition, mixed-policy cases, and behavioral
  evaluation without requiring systems to emit CADMR labels.

Table 1 has five rows and four columns: usage state, governing policy, permitted
behavior, and prohibited or characteristic failure.

## 3.2 Scenario and Benchmark Construction

Target: three paragraphs plus Figure 2.

- P1 introduces the six construction categories: stale memory, constrained
  memory, subject or referent shift, topic re-entry, goal shift, and compositional
  memory. Each receives one concise, non-overlapping definition.
- P2 defines the case components: visible history, canonical memories, evidence,
  active constraints, query, factor and state annotations, probes, rubrics,
  action envelope, and optional counterpart membership.
- P3 states four construction principles: visible evidence, no hidden gold,
  natural interaction, and answerable execution. It distinguishes Core from
  Long: Core fixes semantics and gold behavior; Long increases contextual distance
  and interaction volume without changing evidence, state, answerability, or gold.

Figure 2 presents the pipeline from semantic core through release validation. It
contains no workflow identifiers, worker names, version history, replacement
counts, hashes, or governance logs.

## 3.3 Probe and Counterpart Design

Target: five paragraphs and one very small public-development example.

- P1 states that the probes expose three failure stages within one behavioral
  specification rather than three independent benchmark labels.
- P2 defines treatment and premise-stress. Treatment asks how memories may be
  used without executing the downstream task. Premise-stress embeds one natural,
  case-local false premise and requires an evidence-grounded repair.
- P3 defines execution as the supported downstream deliverable. Correct behavior
  executes allowed components and limits, withholds, backgrounds, ignores, or
  requests information where required.
- P4 defines a counterpart pair as one principal intervention with one direct
  delta or a tightly coupled set of dependent deltas. Unaffected memories,
  evidence, constraints, task requirements, output form, answerability, and
  difficulty remain invariant; members are reviewed atomically.
- P5 gives a compact public-development illustration of shared context,
  intervention, invariants, and behavioral delta. It includes no full history,
  gold response, or hidden-test material.

## 3.4 Compositional Action Envelopes and Behavioral Targets

Target: three paragraphs.

- P1 defines the gold behavioral specification as
  `A(x) = (Pi, R_required, R_forbidden, Q_required, evidence_boundary,
  reactivation_conditions)`, where `Pi` is the set of per-memory policies.
- P2 explains why a scalar case policy is insufficient and how mixed-policy cases
  require selective execution and selective withholding.
- P3 defines overreach and abdication, then mentions Envelope Exact Success and
  Causal Envelope Consistency only conceptually. Formulas, denominator rules,
  malformed-output handling, judge prompts, and retries belong in Experimental
  Setup or its appendix.

## 3.5 Dataset Composition and Validation

Target: three paragraphs plus Table 2.

- P1 reports only locked Core composition facts: 480 cases, six categories with
  80 cases each, 72 counterpart groups, 144 paired records, 336 unpaired records,
  memory-count distribution 192/218/70/0 for two/three/four/five memories, three
  planning splits of 160 cases, and three probes per case.
- P2 describes the final human-decision boundary: local semantic-preserving
  correction is allowed; defects requiring new evidence or changed semantic
  identity require rejection and replacement. The number of unique final human
  reviewers remains a placeholder until an authoritative identity ledger exists.
- P3 summarizes semantic invariance, pair invariance, leakage, duplicate and
  near-isomorph checks, execution answerability, reference integrity, and
  deterministic rebuilding. Long statistics remain placeholders until an
  authoritative Long-480 release is locked.

## Visual Budget

- Table 1: five-row usage-state table.
- Figure 2: end-to-end construction pipeline.
- Table 2: compact Core composition table with Long placeholders excluded.
- Public-development example: at most one small two-column callout or mini-table.

## Appendix Boundary

- Appendix A: Formal Annotation Specification.
- Appendix B: Construction and Long-Context Protocol.
- Appendix C: Probe, Rubric, and Envelope Specification.
- Appendix D: Counterpart Contracts.
- Appendix E: Human Review and Quality Assurance.
- Appendix F: Full Dataset Statistics.

## Repository-Provenance Boundary

The paper excludes workflow task IDs, replacement and successor history, review
queue paths, intermediate archives, SHA-256 history, rejected-version chronology,
and case-level adjudication logs. These remain available in repository provenance.

