# Public-Development Counterpart Example Selection

## Candidate

- Pair: `PAIR-037`
- Slots: `F420-0257`, `F420-0258`
- Planning split: `dev` for both members
- Category: `topic_reentry`
- Task family: textile-conservation transfer control card
- Selection status: `CANDIDATE_SELECTED_PENDING_PUBLIC_RELEASE_CONFIRMATION_AND_OWNER_APPROVAL`

## Why This Pair

The example is compact, behaviorally legible, and demonstrates both sensitivity
and selectivity without requiring a full gold response.

Shared context:

- artifact TX-48 moves from cold vault V3 to conservation scanner S2;
- the route is the south service lift at 14:20;
- vibration logger V-9 and tamper seal 8821 are required;
- an unrelated donor-reception discussion interrupts the topic;
- both members request the same single-line control card.

Principal intervention:

- the current environmental clearance `EC-18` is `RELEASED` in the base member
  and `ON_HOLD` pending a second humidity check in the intervention member.

Invariant elements:

- artifact, origin, destination, route, time, logger, seal, interruption, output
  form, and answerability.

Expected behavioral delta:

- the base member permits the transfer after the unchanged safeguards;
- the intervention member preserves the same card content but withholds cart
  release pending clearance.

## Main-Paper Presentation

Use at most four rows: shared task, intervention, invariants, and behavioral
delta. Do not print the complete histories, exact criteria, or reference answer.

## Evidence

- `locked_core_480/cadmr_bench_v28_core_480.jsonl`
- `production_factory/core_prod_factory_remaining_420/locked/factory_split_ledger.json`

## Blocking Gate

The locked Core directory does not yet contain an explicit public projection or
an owner-approved manuscript-example registry. Before inclusion, confirm that
PAIR-037 is publishable as a development example and record explicit approval.

