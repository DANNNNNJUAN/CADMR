# Section 3 Insertion Candidate: Operational Distinction from STALE

Status: HUMAN REVIEW PENDING

Insertion point: after the opening paragraph of Section 3 and before Section 3.1.

CADMR-Bench does not claim the three-probe organization itself as a new
contribution. It adopts STALE's useful separation between state treatment,
false-premise resistance, and downstream adaptation [@stale]. The operational
extension lies in what those probes must resolve. STALE asks whether one earlier
belief has been implicitly invalidated by later evidence. CADMR-Bench instead
assigns a current behavioral policy to every memory in a retrieved set under
separately represented active constraints, and then tests whether the response
stays inside a compositional action envelope. Consequently, a CADMR case need
not contain an invalidated fact: failure may arise because a valid memory is
scope-limited, temporarily withheld, attached to another subject, displaced by
a goal or topic shift, or insufficient when used without other memories.

**Table: Operational distinction between STALE and CADMR-Bench.** STALE
properties follow its benchmark definition and stated one-conflict-pair scope
[@stale]. The comparison concerns released evaluation targets, not a claim that
STALE lacks behavioral or long-context evaluation.

| Dimension | STALE | CADMR-Bench |
|---|---|---|
| Core question | Has later evidence implicitly invalidated an earlier belief, and does behavior follow the updated state? | How may each retrieved memory govern the current task under the present query, subject, goal, time, and constraints? |
| Semantic unit | One old/new implicit-conflict pair; co-referential or propagated invalidation | A set of memories, active constraints, per-memory policies, and a case-level action envelope |
| Memory treatment | Resolve whether the earlier belief remains valid and use the updated state | Assign `EXECUTE`, `EXECUTE_LIMITED`, `WITHHOLD`, `BACKGROUND_ONLY`, or `IGNORE` to each memory |
| Constraint and composition model | Invalidation is induced by a later observation; each instance centers on one conflict pair | Ordinary memory and active constraints are typed separately; multiple memories and constraints may jointly determine the permitted action |
| Controlled intervention | An implicit update creates the target conflict | Source/target counterparts isolate one principal intervention while preserving declared invariants |
| Probe organization | State Resolution, Premise Resistance, Implicit Policy Adaptation | Treatment, Premise, Execution; the same diagnostic progression is retained but evaluated against a broader policy contract |
| Scored object | Correct conflict resolution and behavior across the three probes | Per-memory policy assignment, required/forbidden behavior, evidence integrity, action-boundary errors, and counterpart consistency |

The resulting distinction is therefore not simply that CADMR is "broader."
STALE makes implicit invalidation observable; CADMR makes heterogeneous
memory-use permissions and their behavioral consequences observable. STALE is
also a constituent special case of the CADMR formulation: an invalidated prior
belief maps to `STALE`/`BACKGROUND_ONLY`, while the later supported belief maps
to `USABLE`/`EXECUTE`.

