# Appendix B. Long-30 Construction Details

Status: WORKING-DRAFT APPROVED — FINAL APPROVAL PENDING

## B.1 Authority and Projection Boundary

Long construction begins from a locked Core record. The projection preserves the Core identifier, category, difficulty and split assignments, counterpart identity, canonical memories, visible evidence, factor assignments, usage states, policies, temporal relations, probes, criteria, action envelope, and execution answerability. The Long layer may add contextual distance, interaction volume, session-local irrelevant conversation, and surface variation, but it may not alter the decision problem. Each projected history contains a fixed chronological sequence of sessions, and each production slot remains traceable to exactly one locked Core source.

The construction protocol was locked using the thirty-history package as protocol evidence; that protocol lock did not itself promote those histories as a dataset. The later Long-30 release entered locked status through its separate human-confirmation and final-lock process. Appendix E reports the resulting release composition and validation counts. This appendix states the construction rules and does not repeat those release statistics.

## B.2 Session Semantic Contracts

Every session is specified before surface dialogue is written. Its semantic contract binds the history and session identity, chronological index, functional role, role label, semantic effect, visible fact identifiers, touched memories, and any effects on authority, constraints, referents, time, or reactivation. It also records later dependencies, permitted session-local facts, forbidden implications, and the planned message-necessity class. These fields define what the dialogue may mean; wording is not allowed to create evidence or effects absent from the contract.

| Contract group | Bound fields and purpose |
|---|---|
| Identity and role | History/session identifiers, order, functional role, role label, and semantic effect |
| Visible support | Visible fact identifiers and canonical memories touched by the session |
| Decision effects | Authority, constraint, referent, temporal, and reactivation effects |
| Dependency and locality | Later dependencies, allowed local facts, and forbidden implications |
| Dialogue structure | Planned message-necessity class and its deletion-test justification |

In the materialized histories, dialogue-structure metadata is synchronized under each session's `naturalization_metadata`. The `information_release_map` ties registered visible facts to the turns that release them, `planned_message_count` records the admitted structure, and `deletion_test_contract` states which fact-bearing turns cannot be removed without loss. These metadata describe the final visible messages; they cannot add evidence or repair a semantic gap by declaration.

## B.3 Global Planning and Micro-Scenarios

Construction first assigns every session a role in a global history plan so that evidence, updates, distractors, and local conversation remain chronologically coherent. A micro-scenario is then specified before dialogue generation. The plan records the session purpose, user act, response function, visible facts, decision criterion, determinacy, permitted conclusion, prohibited claims, expiration rule, later-session relation, template risk, and counterpart relation. It constrains meaning and information flow without prescribing a reusable sentence template.

The assistant response must therefore be derivable from information visible by that point in the session. Unsupported dates, statuses, options, preferences, authorizations, constraints, or referents are disallowed even when they would make the exchange sound more complete. Surface naturalization may vary phrasing and local context only within the semantic contract.

## B.4 Message Necessity and Deletion Tests

Two messages are the default session structure. A four-message exchange is admitted only when one clarification dependency is necessary; a six-message exchange requires two sequential dependencies. Expansion is retained only when two independent reviewers agree that deleting the added exchange would create material ambiguity or an incorrect interpretation. Reviewer disagreement collapses the session to the two-message form, and the protocol imposes no quota for any message-count class.

The deletion test is evidence-sensitive rather than stylistic. Each added turn must release or resolve information needed by the later response. Removing a turn must demonstrably remove a registered fact, a necessary clarification, or a required scope resolution. Turns that merely restate visible information, add politeness, or manufacture a dependency fail the test.

## B.5 Noise-Session Non-Persistence

New facts are permitted only inside sessions designated as irrelevant noise with no semantic effect. Such facts are session-local, expire at session end, and may not affect benchmark evidence, authority, constraints, referents, reactivation, temporal truth, probes, answerability, execution behavior, or any later session. Noise may not invent reasons, selection criteria, costs, safety claims, or reliability claims that could change the correct action. This non-persistence rule allows conversational distance and surface diversity while preserving the Core endpoint.

## B.6 Role Separation, Repair, and Admission

The construction workflow separates generation from adjudication. An Author prepares the plan and dialogue. An independent Reviewer checks grounding and may request or apply only bounded semantic-preserving repair with zero added evidence. A read-only Auditor evaluates the Reviewer-final candidate but cannot modify the candidate or populate human-decision fields. AI judgments remain advisory.

Detected issues are registered at exact history, session, pair, validator, and field locations. Permitted remedies are local deterministic repair, session-level semantic-preserving rewrite, or atomic replacement of both counterpart members. Local and session repairs are bounded to two passes, while a rejected pair may receive at most three fresh attempts. Counterparts are planned, reviewed, selected, and admitted atomically: the principal intervention and authorized dependent deltas must be preserved without surface mirroring or an orphaned pair member. Any unresolved semantic, pair, grounding, deletion, or source-integrity failure blocks admission.

Human review controls exceptions, semantic-risk repairs, replacements, and the required stratified spot check. A human may accept, correct and accept with exact final values, or reject and replace. No AI recommendation may be copied into a human-decision field. The locked Long-30 release is the product of that separate human authority and final validation; the present Appendix B draft remains pending manuscript review.

## CITATION REQUESTS — SEND TO CHATGPT

None. This appendix restates checksum-bound repository contracts and introduces no literature-dependent claim.
