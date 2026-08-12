# Reviewer Feedback Resolution, 2026-08-09

Status: HUMAN_REVIEW_PENDING

This memo records manuscript revisions made in response to the latest
scientific and structural review. It does not approve a section, alter an
experiment, or promote a benchmark or evaluator.

## Resolved in the working draft

- Temporal `UNKNOWN` is now defined as absence of a separate lifecycle label
  after validity has independently been judged `VALID`; unresolved validity is
  represented by `UNCERTAIN` and cannot derive `USABLE`.
- `NOISE` is explicitly described as a behavioral exclusion or action-policy
  equivalence class, not a unified semantic category. Attributes and reason
  codes preserve whether exclusion came from insufficiency, irrelevance, empty
  content, or subject mismatch.
- Introduction literature coverage was compressed; Related Work was reorganized
  around construction, maintenance, observability, evolution, and
  memory-to-action coupling.
- Section 3 now organizes the six categories by the governing relation that
  changes and includes one shared-contract running example across Treatment,
  Premise stress, and Execution.
- Section 4 now points to a compact framework-overview figure source covering
  the write, retrieval, factorization, derivation, generation, and verification
  path.
- Appendix E now states the two-pass Judge protocol, exact agreement fields,
  retry bounds, disagreement adjudication input, and deterministic scoring
  boundary.
- Long inline checksums and internal status tokens were moved out of manuscript
  prose and delegated to the artifact manifest.

## Open scientific gates

- The frozen CADMR-AE-v1.2 candidate does not meet its preregistered 0.80 exact
  Judge-agreement gate in current development runs.
- Agreement with independent human ratings has not been established.
- Criterion satisfiability has a deterministic preflight, but lexical review
  flags still require human resolution before formal release.
- CEC sensitivity to alternative non-compensatory aggregations has not been
  evaluated.
- The judge model and exact provider revision must be pinned in the final
  experimental manifest.
- Abstract, Experimental Setup, Results, Discussion/Conclusion, Limitations,
  and Ethics remain `NOT_READY`; no missing evidence or result is inferred.

## Export and layout follow-up

- Author-year export must map narrative citations to `\citet{}` and
  parenthetical citations to `\citep{}`.
- The new framework figure requires TikZ `positioning` and `arrows.meta` in the
  final venue template.
- Formula wrapping and final pagination must be rechecked after the complete
  paper is exported; the current preview is not a submission layout.
