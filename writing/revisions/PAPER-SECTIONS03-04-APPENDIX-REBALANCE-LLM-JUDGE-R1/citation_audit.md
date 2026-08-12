# Citation Audit: LLM-as-Judge Reliability

Status: VERIFIED SOURCES; MANUSCRIPT ADOPTION COMPLETE

## Verified Sources

| Key | Primary source | Verified support | Boundary |
|---|---|---|---|
| `llm_as_judge_mtbench` | Zheng et al., NeurIPS 2023 Datasets and Benchmarks | Strong LLM judges can approximate human preferences; position, verbosity, self-enhancement, and reasoning limitations are documented | Does not establish that every judge/model/task is reliable |
| `g_eval` | Liu et al., EMNLP 2023 | Explicit evaluation steps and form filling can improve human correlation for studied NLG tasks; evaluator bias remains possible | Results are task- and model-specific |
| `closer_llm_evaluation` | Chiang and Lee, Findings of EMNLP 2023 | Prompting, explanation, and output format affect human correlation | Does not imply explanations remove all judge error |

Metadata was checked against the official NeurIPS proceedings or ACL Anthology
record and against the downloaded primary PDF. BibTeX entries use those official
records; no metadata was inferred from secondary summaries.

## Supported Manuscript Claim

The combined evidence supports a deliberately bounded statement:

> LLM judges are useful for scalable semantic evaluation, but known biases and
> protocol sensitivity motivate explicit criteria, condition blinding, repeated
> judgments, disagreement adjudication, and deterministic aggregation.

The sources do not directly validate CADMR-AE. Reliability of the CADMR judge
must still be established empirically against human annotations before final
result authority.

## Files Updated

- `references/references.bib`
- `references/papers/llm_as_judge_mtbench.pdf`
- `references/papers/g_eval.pdf`
- `references/papers/closer_llm_evaluation.pdf`
- `writing/citation_manifest.yaml`
- `writing/citation_requests.yaml`
- `writing/sections/10_appendix/final.md`
- `writing/sections/10_appendix/merged_draft.md`

## Audit Result

Metadata verification: PASS.

Claim-to-source fit: PASS with the bounded wording above.

Citation insertion: present in the approved Appendix E.5 working draft.
