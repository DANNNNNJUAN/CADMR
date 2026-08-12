# CADMR-Bench Citations

## Citation Request Contract

Every literature-dependent sentence must map to `writing/citation_requests.yaml` with:

- the exact manuscript sentence;
- section, task, and paragraph IDs;
- claim type and evidence needed;
- candidate paper names as search hints only;
- preferred source types and sensitivity;
- request status and verified citation keys.

Candidate names never count as verified citations. Missing requests may remain during drafting,
merging, review, and working-draft approval. Required requests must be inserted and audited before
final approval.

## Required Topics

- BENCH-T01 is a repository-grounded task definition and introduces no external comparative, novelty, or adopted-concept claim requiring a citation.
- BENCH-T02 defines a repository-specific taxonomy and likewise introduces no external comparative, novelty, or adopted-concept claim requiring a citation.
- BENCH-T03 documents repository construction and release facts and introduces no external methodological, comparative, or novelty claim requiring a citation.
- BENCH-T04 documents repository-implemented presentation, scoring, aggregation, and diagnostic behavior and introduces no external methodological, comparative, or novelty claim requiring a citation.
- BENCH-T05 reports a repository-grounded release audit and introduces no external methodological, comparative, or novelty claim requiring a citation.
- Later construction and evaluation tasks must register requests if they introduce literature-dependent methodological claims.

## Verified Support

None required by BENCH-T01. Repository paths are recorded in `evidence.md` and the task output rather than as manuscript citations.

BENCH-T02 also requires no external citation. Its definitions and caveats are supported by repository schemas, builders, data, and framework boundary checks.

BENCH-T03 also requires no external citation. Its construction, provenance, validation, checksum, and coverage statements are supported by local scripts, artifacts, manifests, and reports.

BENCH-T04 also requires no external citation. Its evaluation-protocol statements are supported by local evaluator code, tests, documentation, and the locked release artifact.

BENCH-T05 also requires no external citation. Its structural, similarity, leakage, probe, rubric, coverage, and provenance findings are supported by local code, artifacts, reports, and newly recorded internal audits.

## Missing Or Unsupported Support

- None for BENCH-T01.
- None for BENCH-T02.
- None for BENCH-T03.
- None for BENCH-T04.
- None for BENCH-T05.
- Citation coverage for later CADMR-Bench tasks remains NOT_CHECKED.

## Task Output

Every prose task ends with `CITATION REQUESTS — SEND TO CHATGPT`, containing only unresolved
structured requests for that task.

## BENCH-WRITE-T01R Citation Audit

- Citation status: `NOT_REQUIRED_FOR_CURRENT_PROSE`.
- The Section 03 draft makes repository-specific design, protocol, construction,
  review, release, and numerical claims supported by local locked artifacts.
- Comparative literature claims are not introduced; background comparisons remain
  in Section 02.
- No citation key was added, removed, or modified.
- No unresolved citation request was identified.

## BENCH-WRITE-T02R Citation Audit

- Citation status: `CITATION_COMPLETE`.
- The five-subsection revision introduces no external comparative or historical
  claim and therefore requires no new citation.
- Existing citation keys and bibliography metadata were not modified.
- No unresolved citation request was created.
