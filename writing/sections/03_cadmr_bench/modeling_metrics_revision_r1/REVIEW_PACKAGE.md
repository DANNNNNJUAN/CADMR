# REVIEW PACKAGE — COPY THIS ENTIRE SECTION TO CHATGPT

Task: `PAPER-SECTION03-MODELING-METRICS-APPENDIX-REVISION-R1`

Status: `CANDIDATE_READY_FOR_HUMAN_REVIEW`

## Changed files

- `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/section03_revision.md`
- `writing/sections/10_appendix/modeling_metrics_revision_r1/appendix_b_e_revision.md`
- `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/manifest.yaml`
- `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/evidence_ledger.jsonl`
- `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/structured_diff.md`
- `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/validation_report.json`
- `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/human_review/review_index.md`
- `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/human_review/human_review_queue.jsonl`
- `writing/sections/03_cadmr_bench/modeling_metrics_revision_r1/SHA256SUMS.txt`

The full new manuscript content is the checksum-bound pair:

- Section 3.1-3.4: SHA-256 `6cdc498fc96e0a9596d8a01e17d73cb18b9ee4695121dd2f459b151166d404de`
- Appendices B/E: SHA-256 `b3d997cc7491b3a81a47410fc2b1adae73bc8d98c225b512ad697d7f511b8c3e`

## Scientific changes

1. Section 3.1 now defines the benchmark case, model-facing view, response function, per-memory adjudication, action envelope, and behavioral target.
2. Section 3.2 is reduced from 494 to 253 words and retains only the benchmark design and four-stage construction logic.
3. Section 3.3 formalizes the three probes and counterpart source/target/intervention/invariant structure.
4. Section 3.4 now defines EES, BU, MPA-F1, EIR, overreach, abdication, Pair EES, and CEC, including denominator and missing-response rules.
5. Appendix B adds a field crosswalk and a complete gallery-lighting worked example grounded in the locked Long-30 record.
6. Appendix E adds the structured judgment contract, scoring details, a source-verified counterpart example, and a diagnostic reading guide.
7. Section 3.5 and all final dataset scope, split, composition, and release-validation claims are deferred until Long-480 is complete.

## Claims and evidence

- No new literature claim or citation was added.
- Existing verified keys `locomo`, `longmemeval`, `stale`, and `mem2actbench` are preserved.
- Metric definitions reproduce canonical CADMR-AE-v1.1; the protocol remains specified but not implemented.
- The gallery example and `V28P-CONSTRAINED-01` pair were checked directly against the locked Long-30 file.

## TODO markers

- One `TODO-HUMAN-DECISION`: authorize or reject use of the gallery case as the public demonstration instance.
- Five `TODO-EVIDENCE` items: evaluator conformance, judge stability, judge-human agreement, Long-480 release statistics, and model results.

## Validation

- Structural checks: `PASS`
- Section 3.5 absence: `PASS`
- 3.2 compression: `PASS` (`48.8%` reduction)
- Gallery memory-state-policy trace: `PASS`
- Counterpart policy delta: `PASS`
- Long-480 statistics not claimed: `PASS`
- Experiments run: `false`
- Authoritative working drafts modified: `false`

## Human decisions required

Eight decisions remain `PENDING`: `S03-MMR-01` through `S03-MMR-05`, `APP-B-MMR-01`, `APP-E-MMR-01`, and `APP-E-MMR-02`.

If all eight units and the public-example designation are accepted, the repository owner may reply:

```text
我作为仓库所有者，已审阅 Section 3 建模、指标与附录修订的八个审核单元。
S03-MMR-01 至 S03-MMR-05、APP-B-MMR-01、APP-E-MMR-01 和
APP-E-MMR-02 均决定为 ACCEPT_REVISION。
我确认 Appendix B 所列 gallery-lighting case 可作为公开说明案例；
在最终数据划分中不得将其作为未公开 held-out 测试项。
我授权注册并执行 REAL-HUMAN-SECTION03-MODELING-METRICS-APPENDIX-REVIEW，
仅采用本审核包中 checksum-bound 的 Section 3.1-3.4 与 Appendix B/E 候选。
Section 3.5 继续延期，直至 Long-480 完成并另行审核。
该决定不构成 FINAL_APPROVED 或 Overleaf-ready，也不授权 Section 4、
Long-480 构造、评价器实现、实验或结果写作。
```

Next recommended task: real-human review only. Do not adopt or merge the candidates without the explicit decision above or an exact corrected decision package.
