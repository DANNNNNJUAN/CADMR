# EVAL-V28-LONG30-GPT54MINI-BASELINE-CADMR-REAL-RUN Governance Authorization

- Authorization date: `2026-08-05`
- Direct repository-owner authorization: confirmed in the current conversation
- Long-30 SHA-256: `e6a9b284e988d2aba16ade021b8c18ee856b234c029bdc6d7b104481cb61208e`
- Core-480 SHA-256: `4346715b9d04acbb589a3c8cdc5f6fb10908eb6786fc8f1a0d7abe10a24883f7`
- Real OpenRouter calls: authorized for this task only
- Paper-formal result and global experiment approval: prohibited

The repository owner authorizes EVAL-V28-LONG30-GPT54MINI-BASELINE-CADMR-REAL-RUN to use the checksum-bound locked Long-30 and Core-480, the repository .env OpenRouter configuration, and the existing deterministic scorer for one canary followed by a complete 30-history, 90-probe Baseline and CADMR comparison. Both conditions use the same model, temperature zero, and output cap. CADMR replays each visible history exactly once and runs the three probes from independent copies of one cached snapshot. Gold annotations remain scorer-only. The task may write model outputs, call and retry logs, token and available cost telemetry, deterministic scores, comparisons, validation, and checksums only under its dedicated task directory. Long-480, source or model/scorer changes, historical-result edits, manuscript changes, paper-result claims, and global experiment approval remain prohibited.
