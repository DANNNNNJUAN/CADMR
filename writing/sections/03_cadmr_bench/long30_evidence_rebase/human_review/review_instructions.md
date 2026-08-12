# Long-30 Section 03 Human Review Instructions

Review the eight units in `human_review_queue.jsonl` against the locked Long-30 release and the previous approved Section 03 working draft.

Allowed decisions:

- `ACCEPT_REVISION`
- `CORRECT_REVISION`
- `REJECT_REVISION`

For `CORRECT_REVISION`, provide exact replacement wording. Every decision remains `PENDING` until the repository owner returns an explicit completed review. This package does not approve, merge, export, or final-approve Section 03.

Review priorities:

1. Scientific identity: Long-30, not Core-480 or an unrealized Long-480, is the reported dataset.
2. Semantic fidelity: the Core source remains a fixed semantic contract, not a second reported benchmark.
3. Construction accuracy: session contracts, micro-scenarios, message necessity, bounded repair, and human locking match repository evidence.
4. Statistical accuracy: every visible number is reproduced from the locked dataset or lock reports.
5. Scope: no evaluator operation or model result is reported.
