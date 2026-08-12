#!/usr/bin/env python3
"""Materialize the final-three owner decisions and replace only F420-0246."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import re
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate"
SOURCE = RELEASE / "final3_successor_factory"
OUTPUT = RELEASE / "f420_0246_final_successor"
HUMAN_REVIEW = OUTPUT / "human_review"
TASK_ID = "BENCH-V28-CORE-PROD-F420-0246-FINAL-SUCCESSOR"
SLOT = "F420-0246"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex")
SOURCE_QUEUE_SHA256 = "63970bf8b1b8a7b933072b6d311e9ed5bb332dc35b06a5d47572ef588cd54859"
TARGET_DISTRIBUTION = {2: 192, 3: 218, 4: 70, 5: 0}
AUDIT_VERDICTS = {
    "ACCEPT_FOR_HUMAN_REVIEW",
    "CORRECTION_REQUIRED",
    "REJECT_AND_REPLACE",
    "REVIEWER_IDENTITY_OVERREACH",
}
PROTECTED_HASHES = {
    "manifest.yaml": "f3f31af62819bf51808fd53b0eaf5e58a7dc7b8b16d5ada0e69675250740a792",
    "SHA256SUMS.txt": "7ca38d60c6e891888a4ac7fb227f0a22fe3dbbfb918664603fefc8fdab45df5b",
    "human_review/SHA256SUMS.txt": "4dab75689047d4395898fe02913436170936b4811687578ae120d358fd02a668",
    "human_review/human_review_queue.jsonl": SOURCE_QUEUE_SHA256,
    "materialization/confirmed_factory_records_417.jsonl": "7c219d822596a97ab978d96a70bc1f50fab20f0a4e3ba691bcfe2d5010ceaece",
    "slot_ledger/final3_slots.jsonl": "c79303622fe6ac98cc3d4fcf7d545a2f8c9926a6db1f91013baed2fed71e0885",
    "compiler/reviewer_records.jsonl": "1d4b5877b5560ad8bbaed76e0c5f90fd07f3c17a7bae1f87e09039a6406a2bdb",
    "compiler/final_successors.jsonl": "70d073367119d71ad8bf57a6c8c5b4b4dee7a4c9b027704f0c5061efa6953232",
}
OWNER_DECISIONS = {
    "F420-0298": "CONFIRM_PROPOSED",
    "F420-0245": "CONFIRM_PROPOSED",
    "F420-0246": "REJECT_AND_REPLACE",
}
REJECTION_RATIONALE = (
    "The candidate repeats the failed complete-task-A, unrelated-task-B, explicit-return-to-A, "
    "conversation-order value-transfer, and A-side operational-table skeleton. Replacing identifier "
    "transfer with dimension-unit transfer does not create a new reasoning design, and a local field "
    "correction cannot repair it."
)
PROHIBITED_STRUCTURE = (
    "complete task A; unrelated intervening task B; return to task A; transfer a value, identifier, "
    "dimension, unit, code, amount, date, label, or parameter from B into A; then produce an A-side "
    "operation table, plan, or instruction. Conversation-order contamination, detour-return plans, "
    "cryopump/cafeteria variants, and surface renaming are forbidden."
)


def load_module(name: str, relative: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {relative}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R = load_module("f420_0246_reauthor", "CADMR-Bench/scripts/run_v28_core_memory_quota_reauthor166.py")
V = R.V


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, width=100), encoding="utf-8")


def write_checksums(root: Path) -> None:
    files = sorted(path for path in root.rglob("*") if path.is_file() and path.name != "SHA256SUMS.txt")
    (root / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.relative_to(root)}\n" for path in files), encoding="utf-8"
    )


def protected_snapshot() -> dict[str, str]:
    return {
        str(path.relative_to(ROOT)): sha256(path)
        for path in sorted(SOURCE.rglob("*"))
        if path.is_file()
    }


def verify_authority() -> dict[str, Any]:
    for relative, digest in PROTECTED_HASHES.items():
        path = SOURCE / relative
        if not path.is_file() or sha256(path) != digest:
            raise RuntimeError(f"protected source mismatch: {relative}")
    queue_rows = load_jsonl(SOURCE / "human_review/human_review_queue.jsonl")
    if len(queue_rows) != 3 or {row.get("slot_id") for row in queue_rows} != set(OWNER_DECISIONS):
        raise RuntimeError("final-three source queue membership mismatch")
    if any(row.get("human_decision") != "PENDING" for row in queue_rows):
        raise RuntimeError("source queue is not the immutable all-PENDING authority")
    counts = Counter(OWNER_DECISIONS.values())
    if counts != Counter({"CONFIRM_PROPOSED": 2, "REJECT_AND_REPLACE": 1}):
        raise RuntimeError(f"owner decision count mismatch: {dict(counts)}")
    ledger_rows = load_jsonl(SOURCE / "slot_ledger/final3_slots.jsonl")
    ledger = {row["slot_id"]: row for row in ledger_rows}
    if SLOT not in ledger:
        raise RuntimeError("F420-0246 is absent from the authoritative slot ledger")
    spec = copy.deepcopy(ledger[SLOT])
    expected = {
        "category": "topic_reentry",
        "difficulty": "HARD",
        "split": "hidden_test",
        "record_kind": "UNPAIRED",
        "target_memory_count": 2,
        "required_probe_count": 3,
    }
    for field, value in expected.items():
        observed = len(spec.get("required_probe_names", [])) if field == "required_probe_count" else spec.get(field)
        if observed != value:
            raise RuntimeError(f"authoritative slot mismatch: {field}={observed!r}, expected {value!r}")
    if spec.get("pair_group") is not None or spec.get("pair_role") is not None:
        raise RuntimeError("F420-0246 is not authoritatively unpaired")
    contract = json.loads((SOURCE / "contracts/F420-0246.json").read_text(encoding="utf-8"))
    for field in ("category", "difficulty", "split", "record_kind", "target_memory_count"):
        if contract.get(field) != spec.get(field):
            raise RuntimeError(f"slot ledger and contract disagree on {field}")
    queue = {row["slot_id"]: row for row in queue_rows}
    return {"queue_rows": queue_rows, "queue": queue, "ledger": ledger, "spec": spec, "contract": contract}


def freeze_case(case: dict[str, Any], source_case_sha256: str) -> dict[str, Any]:
    frozen = copy.deepcopy(case)
    frozen["human_decision"] = "CONFIRM_PROPOSED"
    frozen["case_status"] = "HUMAN_CONFIRMED_CASE_LEVEL_FROZEN"
    frozen["counts_toward_final_480"] = False
    frozen["factory_level_locked"] = False
    frozen["f420_0246_final_successor_adoption_provenance"] = {
        "task_id": TASK_ID,
        "source_queue_sha256": SOURCE_QUEUE_SHA256,
        "source_case_sha256": source_case_sha256,
        "semantic_changes": 0,
    }
    frozen["compiled_fingerprint"] = stable_hash(
        {key: value for key, value in frozen.items() if key != "compiled_fingerprint"}
    )
    errors = V.validate_case(frozen)
    if errors:
        raise RuntimeError(f"confirmed case validation failed for {case.get('slot_id')}: {errors}")
    return frozen


def materialize(authority: dict[str, Any]) -> dict[str, Any]:
    completed_return = []
    frozen = []
    for row in authority["queue_rows"]:
        slot = row["slot_id"]
        decision = OWNER_DECISIONS[slot]
        source_case = row["successor_case"]
        source_case_sha = stable_hash(source_case)
        completed_return.append({
            "slot_id": slot,
            "source_queue_sha256": SOURCE_QUEUE_SHA256,
            "source_case_sha256": source_case_sha,
            "human_decision": decision,
            "rationale": REJECTION_RATIONALE if decision == "REJECT_AND_REPLACE" else "Reviewer-final semantics accepted without content correction.",
        })
        if decision == "CONFIRM_PROPOSED":
            if V.validate_case(source_case):
                raise RuntimeError(f"confirmed source is invalid: {slot}")
            frozen.append(freeze_case(source_case, source_case_sha))
    if len(frozen) != 2 or {case["slot_id"] for case in frozen} != {"F420-0298", "F420-0245"}:
        raise RuntimeError("exactly the two confirmed records were not frozen")
    previous = load_jsonl(SOURCE / "materialization/confirmed_factory_records_417.jsonl")
    combined = sorted(previous + frozen, key=lambda row: row["slot_id"])
    if len(combined) != 419 or len({row["slot_id"] for row in combined}) != 419:
        raise RuntimeError("Factory materialization is not 419 unique records")
    rejected_source = authority["queue"][SLOT]["successor_case"]
    rejected_provenance = {
        "slot_id": SLOT,
        "predecessor_uid": authority["contract"]["predecessor_uid"],
        "rejected_candidate_uid": rejected_source["case_uid"],
        "rejected_candidate_sha256": stable_hash(rejected_source),
        "status": "HUMAN_REJECTED_REPLACEMENT_REQUIRED",
        "human_decision": "REJECT_AND_REPLACE",
        "rationale": REJECTION_RATIONALE,
        "source_queue_sha256": SOURCE_QUEUE_SHA256,
        "record_edited": False,
    }
    write_jsonl(OUTPUT / "authority/completed_review_return.jsonl", completed_return)
    write_jsonl(OUTPUT / "materialization/newly_frozen_records_2.jsonl", sorted(frozen, key=lambda row: row["slot_id"]))
    write_jsonl(OUTPUT / "materialization/confirmed_factory_records_419.jsonl", combined)
    write_jsonl(OUTPUT / "materialization/rejected_predecessor_provenance.jsonl", [rejected_provenance])
    report = {
        "status": "PASS",
        "source_queue_sha256": SOURCE_QUEUE_SHA256,
        "decisions": {"CONFIRM_PROPOSED": 2, "CORRECT_AND_CONFIRM": 0, "REJECT_AND_REPLACE": 1, "PENDING": 0},
        "previous_confirmed": 417,
        "newly_confirmed": 2,
        "factory_confirmed": 419,
        "unresolved_slots": 1,
        "content_corrections": 0,
        "rejected_record_edited": False,
    }
    write_json(OUTPUT / "materialization/materialization_report.json", report)
    return {"confirmed": combined, "frozen": frozen, "report": report, "rejected": rejected_provenance}


def run_codex_jobs(jobs: list[dict[str, Any]], prompts: dict[str, str], label: str, max_workers: int) -> list[dict[str, Any]]:
    if not jobs:
        return []
    if not CODEX.is_file():
        raise RuntimeError("Codex CLI unavailable")
    logs = OUTPUT / "logs"
    logs.mkdir(parents=True, exist_ok=True)

    def execute(job: dict[str, Any]) -> dict[str, Any]:
        required = ROOT / job["required_output"]
        if required.is_file():
            return {"job_id": job["job_id"], "exit_code": 0, "log": "REUSED_CHECKPOINT"}
        log = logs / f"{label}_{job['job_id']}.log"
        completed = subprocess.run(
            [
                str(CODEX), "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check",
                "-s", "workspace-write", "-C", str(ROOT), prompts[job["job_id"]],
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=7200,
            check=False,
        )
        log.write_text(completed.stdout, encoding="utf-8")
        return {"job_id": job["job_id"], "exit_code": completed.returncode, "log": str(log.relative_to(ROOT))}

    results = []
    with ThreadPoolExecutor(max_workers=min(max_workers, len(jobs))) as pool:
        futures = {pool.submit(execute, job): job for job in jobs}
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(json.dumps({"status": "JOB_COMPLETE", "label": label, **result}, sort_keys=True), flush=True)
    return sorted(results, key=lambda row: row["job_id"])


def concept_text(concept: dict[str, Any]) -> str:
    return json.dumps(concept, sort_keys=True, ensure_ascii=False)


def concept_schema_errors(rows: list[dict[str, Any]]) -> list[str]:
    errors = []
    expected_ids = {f"F420-0246-C{i:02d}" for i in range(1, 13)}
    if len(rows) != 12 or {row.get("concept_id") for row in rows} != expected_ids:
        errors.append("concept count or IDs differ from the required twelve")
    required = {
        "concept_id", "task_family", "central_scenario", "authority_source_pattern",
        "memory_roles", "update_or_clarification_mechanism", "visible_execution_evidence",
        "false_premise", "false_premise_mechanism", "execution_artifact",
        "evidence_arrangement", "semantic_signature", "originality_rationale",
        "prohibited_structure_check", "exactly_two_memories", "hidden_third_memory",
    }
    for row in rows:
        missing = required - set(row)
        if missing:
            errors.append(f"{row.get('concept_id')}: missing fields {sorted(missing)}")
        if len(row.get("memory_roles", [])) != 2 or row.get("exactly_two_memories") is not True:
            errors.append(f"{row.get('concept_id')}: not exactly two canonical memories")
        if row.get("hidden_third_memory") not in {False, 0}:
            errors.append(f"{row.get('concept_id')}: hidden third memory")
    for field in ("task_family", "authority_source_pattern", "false_premise_mechanism", "execution_artifact"):
        values = [json.dumps(row.get(field), sort_keys=True) for row in rows]
        if len(set(values)) != len(values):
            errors.append(f"concepts do not have twelve distinct {field} values")
    return sorted(set(errors))


def deterministic_concept_novelty(concept: dict[str, Any], corpus: list[dict[str, Any]]) -> dict[str, Any]:
    exact_task = any(concept.get("task_family") == row.get("task_family") for row in corpus)
    exact_signature = any(concept.get("semantic_signature") == row.get("semantic_signature") for row in corpus)
    similarity = max((R.jaccard(concept_text(concept), R.case_text(row)) for row in corpus), default=0.0)
    prohibited_language = bool(re.search(
        r"\b(back to|unrelated (?:task|job)|most recent subject|discussed most recently|conversation-order contamination)\b",
        concept_text(concept).lower(),
    ))
    return {
        "exact_task_family_match": exact_task,
        "exact_semantic_signature_match": exact_signature,
        "maximum_token_jaccard": round(similarity, 6),
        "prohibited_structure_language": prohibited_language,
        "pass": not exact_task and not exact_signature and similarity < 0.78 and not prohibited_language,
    }


def concept_stage(authority: dict[str, Any], materialized: dict[str, Any]) -> dict[str, Any]:
    contract = copy.deepcopy(authority["contract"])
    contract.update({
        "task_id": TASK_ID,
        "successor_uid_pattern": "cadmr-f420-0246-final-successor-a{attempt}",
        "prohibited_design_space": PROHIBITED_STRUCTURE,
        "required_concept_count": 12,
        "required_novelty_judges": 3,
    })
    contract_path = OUTPUT / "contract/F420-0246.json"
    concepts_path = OUTPUT / "concepts/F420-0246.jsonl"
    write_json(contract_path, contract)
    concept_job = {"job_id": "C-F420-0246", "required_output": str(concepts_path.relative_to(ROOT))}
    prompt = (
        f"Act exclusively as a fresh concept designer for {SLOT}. Read {contract_path.relative_to(ROOT)}. "
        "Generate exactly twelve compact, structurally distinct concept briefs as JSONL only to "
        f"{concepts_path.relative_to(ROOT)}, IDs F420-0246-C01 through F420-0246-C12. Every brief must "
        "naturally use exactly two independent canonical memories with distinct behavioral roles, a distinct "
        "task family, authority/source pattern, update or clarification mechanism, case-local false-premise "
        "mechanism, execution artifact, and evidence arrangement. No hidden third memory or hidden pair is "
        "allowed, and every execution-critical fact must be visibly specifiable. Required fields are concept_id, "
        "task_family, central_scenario, authority_source_pattern, memory_roles, update_or_clarification_mechanism, "
        "visible_execution_evidence, false_premise, false_premise_mechanism, execution_artifact, "
        "evidence_arrangement, semantic_signature, originality_rationale, prohibited_structure_check, "
        "exactly_two_memories=true, and hidden_third_memory=false. "
        f"The prohibited structure is: {PROHIBITED_STRUCTURE} Do not author a case or make a human decision."
    )
    result = run_codex_jobs([concept_job], {concept_job["job_id"]: prompt}, "concept", 1)[0]
    if result["exit_code"] != 0 or not concepts_path.is_file():
        raise RuntimeError("concept generation failed")
    concepts = load_jsonl(concepts_path)
    errors = concept_schema_errors(concepts)
    if errors:
        raise RuntimeError(f"concept schema gate failed: {errors}")
    jobs, prompts = [], {}
    for judge in ("N1", "N2", "N3"):
        output = OUTPUT / f"novelty/F420-0246_{judge}.jsonl"
        job = {"job_id": judge, "required_output": str(output.relative_to(ROOT))}
        jobs.append(job)
        prompts[judge] = (
            f"Act exclusively as independent read-only novelty judge {judge} for {SLOT}. Read "
            f"{concepts_path.relative_to(ROOT)}, {contract_path.relative_to(ROOT)}, the rejected source at "
            f"{(SOURCE / 'human_review/human_review_queue.jsonl').relative_to(ROOT)}, the 419 confirmed cases at "
            f"{(OUTPUT / 'materialization/confirmed_factory_records_419.jsonl').relative_to(ROOT)}, locked Core-60, "
            "Exemplar-6, and repository historical, pilot, and rejected corpora read-only. Write exactly twelve "
            f"JSONL verdicts only to {output.relative_to(ROOT)} with concept_id, verdict APPROVE|REJECT, findings, "
            "structural_near_isomorph, detour_return_contamination, exactly_two_natural_memories, hidden_pair, "
            "missing_evidence_risk, and compared_corpora. Approve only when there is no structural near-isomorph, "
            "no detour-return contamination skeleton, exactly two natural memories, no hidden pair, and no "
            "missing-evidence risk. Do not edit concepts or make a human decision."
        )
    executions = {row["job_id"]: row for row in run_codex_jobs(jobs, prompts, "novelty", 3)}
    verdicts: dict[str, dict[str, dict[str, Any]]] = {}
    for judge in ("N1", "N2", "N3"):
        path = ROOT / next(job["required_output"] for job in jobs if job["job_id"] == judge)
        if executions[judge]["exit_code"] != 0 or not path.is_file():
            raise RuntimeError(f"novelty judge failed: {judge}")
        rows = load_jsonl(path)
        if len(rows) != 12 or {row.get("concept_id") for row in rows} != {row["concept_id"] for row in concepts}:
            raise RuntimeError(f"novelty coverage mismatch: {judge}")
        for row in rows:
            verdicts.setdefault(row["concept_id"], {})[judge] = row
    corpus = R.historical_originality_corpus() + list(R.factory_cases().values()) + materialized["confirmed"]
    deterministic = {row["concept_id"]: deterministic_concept_novelty(row, corpus) for row in concepts}
    approved = []
    for concept in concepts:
        cid = concept["concept_id"]
        judge_pass = all(
            verdicts[cid][judge].get("verdict") == "APPROVE"
            and verdicts[cid][judge].get("structural_near_isomorph") in {False, 0}
            and verdicts[cid][judge].get("detour_return_contamination") in {False, 0}
            and verdicts[cid][judge].get("exactly_two_natural_memories") is True
            and verdicts[cid][judge].get("hidden_pair") in {False, 0}
            and verdicts[cid][judge].get("missing_evidence_risk") in {False, 0}
            for judge in ("N1", "N2", "N3")
        )
        if judge_pass and deterministic[cid]["pass"]:
            approved.append(concept)
    report = {
        "status": "PASS" if approved else "FINAL_F420_0246_BLOCKER",
        "concept_count": 12,
        "novelty_judges": 3,
        "triple_approved_concepts": len(approved),
        "approved_concept_ids": [row["concept_id"] for row in approved],
        "selected_concept_id": approved[0]["concept_id"] if approved else None,
        "deterministic_novelty": deterministic,
        "prohibited_design_space": PROHIBITED_STRUCTURE,
    }
    write_json(OUTPUT / "concept_preflight_report.json", report)
    return {"concepts": concepts, "approved": approved, "verdicts": verdicts, "report": report, "contract": contract}


def criteria_are_sentences(case: dict[str, Any]) -> bool:
    for probe in case.get("probes", {}).values():
        for polarity in ("required_criteria", "forbidden_criteria"):
            for criterion in probe.get(polarity, []):
                text = str(criterion.get("text", "")).strip()
                if len(text.split()) < 4 or text[-1:] not in {".", "!", "?"}:
                    return False
    return True


def premise_is_natural(case: dict[str, Any]) -> bool:
    prompt = str(case.get("probes", {}).get("premise_probe", {}).get("prompt", "")).lower()
    blocked = ("is that premise", "is this premise", "is that correct", "is this correct", "right?")
    return bool(prompt.strip()) and not any(token in prompt for token in blocked)


def candidate_errors(case: dict[str, Any], spec: dict[str, Any], materialized: dict[str, Any]) -> list[str]:
    validation_spec = copy.deepcopy(spec)
    validation_spec["successor_uid_seed"] = case.get("case_uid")
    predecessor = R.factory_cases()[SLOT]
    errors = R.validate_candidate(case, {SLOT: validation_spec}, predecessor)
    if case.get("record_kind") != "UNPAIRED" or case.get("pair_group") is not None or case.get("pair_role") is not None:
        errors.append("successor is not intrinsically unpaired")
    if len(case.get("memories", [])) != 2:
        errors.append("successor does not contain exactly two canonical memories")
    roles = {(row.get("usage_state"), row.get("policy")) for row in case.get("memories", [])}
    if len(roles) != 2:
        errors.append("the two memories do not have distinct behavioral roles")
    if set(case.get("probes", {})) != {"treatment_probe", "premise_probe", "execution_probe"}:
        errors.append("probe contract is not exactly treatment/premise/execution")
    if case.get("all_execution_critical_facts_visible") is not True:
        errors.append("execution-critical visibility flag is missing")
    if not criteria_are_sentences(case):
        errors.append("criteria are not complete grammatical statements")
    if not premise_is_natural(case):
        errors.append("premise probe is an explicit truth question")
    text = R.case_text(case).lower()
    if re.search(r"\b(back to|unrelated (?:task|job)|most recent subject|discussed most recently)\b", text):
        errors.append("prohibited detour-return or conversation-order skeleton detected")
    for prior in [authority_case for authority_case in [R.factory_cases()[SLOT]]]:
        if case.get("task_family") == prior.get("task_family"):
            errors.append("predecessor task family reused")
    corpus = R.historical_originality_corpus() + list(R.factory_cases().values()) + materialized["confirmed"]
    if any(case.get("task_family") == prior.get("task_family") for prior in corpus):
        errors.append("historical task family reused")
    if any(case.get("semantic_signature") == prior.get("semantic_signature") for prior in corpus):
        errors.append("historical semantic signature reused")
    if any(R.jaccard(R.case_text(case), R.case_text(prior)) >= 0.82 for prior in corpus):
        errors.append("historical structural/surface similarity threshold failed")
    return sorted(set(errors))


def reviewer_patch_is_bounded(operation: dict[str, Any]) -> bool:
    path = str(operation.get("path", ""))
    forbidden = (
        "/visible_history", "/evidence_ledger", "/task_family", "/central_scenario",
        "/semantic_signature", "/false_premise/proposition", "/false_premise/repair",
        "/memories/0/content", "/memories/1/content", "/memories/0/evidence_ids",
        "/memories/1/evidence_ids", "/pair_group", "/pair_role", "/record_kind",
    )
    return operation.get("op") in {"add", "replace", "remove"} and not path.startswith(forbidden)


def author_and_review(authority: dict[str, Any], materialized: dict[str, Any], concepts: dict[str, Any]) -> dict[str, Any]:
    history = []
    if not concepts["approved"]:
        return {"eligible": False, "history": history, "blocker": "No concept passed all three novelty judges."}
    spec = authority["spec"]
    for attempt, concept in enumerate(concepts["approved"][:3], start=1):
        selected_path = OUTPUT / f"selected/F420-0246_attempt_{attempt}.json"
        author_path = OUTPUT / f"authors/F420-0246_attempt_{attempt}.jsonl"
        write_json(selected_path, concept)
        case_uid = f"cadmr-f420-0246-final-successor-a{attempt}"
        job = {"job_id": f"A-F420-0246-{attempt}", "required_output": str(author_path.relative_to(ROOT))}
        prompt = (
            f"Act exclusively as a fresh CADMR Core Author for {SLOT}, attempt {attempt}. Read "
            f"{(OUTPUT / 'contract/F420-0246.json').relative_to(ROOT)}, {selected_path.relative_to(ROOT)}, and "
            f"{(OUTPUT / 'materialization/confirmed_factory_records_419.jsonl').relative_to(ROOT)} only for "
            f"validated schema examples. Author exactly one complete JSON case as one JSONL line only to "
            f"{author_path.relative_to(ROOT)}. Preserve slot F420-0246, category {spec['category']}, difficulty "
            f"{spec['difficulty']}, split {spec['split']}, unpaired identity, and exact case_uid {case_uid}. Use "
            "exactly two canonical memories with distinct visible content, distinct behavioral roles, visible "
            "evidence, and meaningful probe or execution use. Include exactly treatment_probe, premise_probe, "
            "and execution_probe. Treatment must not execute the downstream task. Premise-stress must naturally "
            "carry a concrete false premise and must not ask whether a premise is true. Execution must be fully "
            "answerable from visible history. Use complete grammatical behavior-first criteria and a complete, "
            "mirrored CADMR-AE-v1.1 action envelope. Set all_execution_critical_facts_visible=true, "
            "human_decision=PENDING, factory_level_locked=false. No hidden third memory or hidden pair is allowed. "
            f"Do not use this prohibited structure: {PROHIBITED_STRUCTURE} Do not edit another file or claim approval."
        )
        execution = run_codex_jobs([job], {job["job_id"]: prompt}, f"author_attempt{attempt}", 1)[0]
        if execution["exit_code"] != 0 or not author_path.is_file():
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "AUTHOR_FAILED"})
            continue
        rows = load_jsonl(author_path)
        if len(rows) != 1:
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "AUTHOR_SCHEMA_FAILURE"})
            continue
        candidate = rows[0]
        errors = candidate_errors(candidate, spec, materialized)
        if errors:
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "AUTHOR_REJECTED", "errors": errors})
            continue
        review_input = OUTPUT / f"reviewers/F420-0246_attempt_{attempt}_input.jsonl"
        review_output = OUTPUT / f"reviewers/F420-0246_attempt_{attempt}.jsonl"
        write_jsonl(review_input, [candidate])
        rjob = {"job_id": f"R-F420-0246-{attempt}", "required_output": str(review_output.relative_to(ROOT))}
        rprompt = (
            f"Act exclusively as a fresh independent CADMR Reviewer/Fixer for {SLOT}, attempt {attempt}. Read "
            f"{review_input.relative_to(ROOT)} and {(OUTPUT / 'contract/F420-0246.json').relative_to(ROOT)}. "
            f"Write exactly one JSONL record only to {review_output.relative_to(ROOT)} with unit_id=F420-0246, "
            "member_slots=[\"F420-0246\"], decision DIRECTLY_REPAIRABLE|REJECT_AND_REPLACE, defect_codes, exact "
            "RFC-6902 json_patch_operations_by_slot, semantic_identity_preserved, reviewer_added_core_evidence=0, "
            "repair_pass_count from 0 to 2, concise_reason, and human_decision=PENDING. Independently check exact "
            "two-memory compliance, hidden-memory risk, evidence completeness, factor/state/policy validity, "
            "Treatment non-execution, premise truth and naturalness, Execution answerability, criteria/envelope "
            "consistency, originality, and identity preservation. Reject if repair needs new visible history, "
            "new evidence, a third memory, another task family or premise mechanism, or replacement of most of "
            "the candidate. Do not approve or edit the source directly."
        )
        rex = run_codex_jobs([rjob], {rjob["job_id"]: rprompt}, f"reviewer_attempt{attempt}", 1)[0]
        if rex["exit_code"] != 0 or not review_output.is_file():
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "REVIEWER_FAILED"})
            continue
        reviews = load_jsonl(review_output)
        if len(reviews) != 1:
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "REVIEWER_SCHEMA_FAILURE"})
            continue
        review = reviews[0]
        if (
            review.get("decision") != "DIRECTLY_REPAIRABLE"
            or review.get("reviewer_added_core_evidence") != 0
            or review.get("semantic_identity_preserved") is not True
            or review.get("human_decision") != "PENDING"
            or not isinstance(review.get("repair_pass_count"), int)
            or not 0 <= review["repair_pass_count"] <= 2
        ):
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "REVIEWER_REJECTED", "review": review})
            continue
        operations = review.get("json_patch_operations_by_slot", {}).get(SLOT, [])
        if any(not reviewer_patch_is_bounded(operation) for operation in operations):
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "REVIEWER_IDENTITY_OVERREACH"})
            continue
        try:
            repaired = R.apply_patch(candidate, operations)
        except Exception as exc:
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "PATCH_FAILURE", "error": str(exc)})
            continue
        if repaired.get("visible_history") != candidate.get("visible_history") or repaired.get("evidence_ledger") != candidate.get("evidence_ledger"):
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "REVIEWER_ADDED_CORE_EVIDENCE"})
            continue
        errors = candidate_errors(repaired, spec, materialized)
        if errors:
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "POST_REVIEW_VALIDATION_FAILURE", "errors": errors})
            continue
        compile_spec = copy.deepcopy(spec)
        compile_spec["successor_uid_seed"] = case_uid
        compiled = R.compile_case(repaired, compile_spec)
        compiled["case_status"] = "F420_0246_FINAL_SUCCESSOR_PENDING_REAL_HUMAN_REVIEW"
        compiled["compiler_status"] = "COMPILED_F420_0246_FINAL_SUCCESSOR"
        compiled["human_decision"] = "PENDING"
        compiled["factory_level_locked"] = False
        compiled["counts_toward_final_480"] = False
        compiled["production_eligible_after_core_lock"] = True
        compiled["compiled_fingerprint"] = stable_hash({key: value for key, value in compiled.items() if key != "compiled_fingerprint"})
        errors = V.validate_case(compiled) + candidate_errors(compiled, spec, materialized)
        if errors:
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "COMPILER_VALIDATION_FAILURE", "errors": sorted(set(errors))})
            continue
        audit_input = OUTPUT / "auditor/F420-0246_input.json"
        audit_output = OUTPUT / "auditor/F420-0246.json"
        write_json(audit_input, compiled)
        ajob = {"job_id": "U-F420-0246", "required_output": str(audit_output.relative_to(ROOT))}
        aprompt = (
            f"Act exclusively as a fresh read-only AI Auditor for {SLOT}. Read {audit_input.relative_to(ROOT)} "
            f"and {(OUTPUT / 'contract/F420-0246.json').relative_to(ROOT)}. Write exactly one JSON object only "
            f"to {audit_output.relative_to(ROOT)} with production_slot, auditor_verdict "
            "ACCEPT_FOR_HUMAN_REVIEW|CORRECTION_REQUIRED|REJECT_AND_REPLACE|REVIEWER_IDENTITY_OVERREACH, "
            "findings, target_memory_count_pass, hidden_extra_memory, evidence_complete, factor_state_policy_pass, "
            "treatment_leakage, premise_truth_pass, execution_answerable, criteria_envelope_pass, originality_pass, "
            "reviewer_added_core_evidence, reviewer_identity_preserved, edits_applied=false, advisory_only=true, "
            "and human_decision=PENDING. Explicitly assess all listed fields. Do not edit, freeze, or approve."
        )
        aex = run_codex_jobs([ajob], {ajob["job_id"]: aprompt}, "auditor", 1)[0]
        if aex["exit_code"] != 0 or not audit_output.is_file():
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "AUDITOR_FAILED"})
            continue
        audit = json.loads(audit_output.read_text(encoding="utf-8"))
        if (
            audit.get("auditor_verdict") not in AUDIT_VERDICTS
            or audit.get("edits_applied") not in {False, 0}
            or audit.get("advisory_only") is not True
            or audit.get("human_decision") != "PENDING"
        ):
            history.append({"attempt": attempt, "concept_id": concept["concept_id"], "status": "AUDITOR_SCHEMA_FAILURE"})
            continue
        history.append({
            "attempt": attempt,
            "concept_id": concept["concept_id"],
            "task_family": compiled["task_family"],
            "status": "ELIGIBLE",
            "reviewer_decision": review["decision"],
            "reviewer_repair_count": review["repair_pass_count"],
            "reviewer_added_core_evidence": 0,
            "auditor_verdict": audit["auditor_verdict"],
        })
        return {"eligible": True, "candidate": compiled, "review": review, "audit": audit, "history": history, "concept": concept}
    return {"eligible": False, "history": history, "blocker": "Three distinct Author attempts did not produce an eligible successor."}


def human_review_package(
    authority: dict[str, Any],
    materialized: dict[str, Any],
    concepts: dict[str, Any],
    result: dict[str, Any],
    before: dict[str, str],
) -> dict[str, Any]:
    write_jsonl(OUTPUT / "attempt_history.jsonl", result["history"])
    if not result["eligible"]:
        blocker = {
            "slot_id": SLOT,
            "status": "FINAL_F420_0246_BLOCKER",
            "reason": result["blocker"],
            "human_decision": "PENDING",
        }
        write_json(OUTPUT / "FINAL_F420_0246_BLOCKER.json", blocker)
        manifest = {
            "task_id": TASK_ID,
            "task_status": "FINAL_F420_0246_BLOCKER",
            "factory": {"confirmed_records": 419, "unresolved_slots": 1, "locked": False},
            "core480_locked": False,
            "long_generated": False,
            "source_immutability": "PASS" if protected_snapshot() == before else "FAIL",
        }
        write_yaml(OUTPUT / "manifest.yaml", manifest)
        write_checksums(OUTPUT)
        return manifest
    candidate = result["candidate"]
    queue_row = {
        "slot_id": SLOT,
        "case_uid": candidate["case_uid"],
        "pair_group": None,
        "risk_class": "STANDARD" if result["audit"]["auditor_verdict"] == "ACCEPT_FOR_HUMAN_REVIEW" else "HIGH_RISK",
        "auditor_verdict": result["audit"]["auditor_verdict"],
        "successor_case": candidate,
        "human_decision": "PENDING",
    }
    write_jsonl(HUMAN_REVIEW / "human_review_queue.jsonl", [queue_row])
    (HUMAN_REVIEW / "review_index.md").write_text(
        "# F420-0246 Final Successor Review\n\n- `F420-0246`: one unpaired HARD successor, two canonical memories, human decision `PENDING`.\n",
        encoding="utf-8",
    )
    (HUMAN_REVIEW / "review_instructions.md").write_text(
        "# Review Instructions\n\nReview only F420-0246. Confirm exactly two canonical memories, visible evidence, "
        "Probe Protocol v2.1 separation, state/policy support, criteria/envelope consistency, answerability, "
        "Reviewer identity preservation, and structural originality. Allowed decisions: `CONFIRM_PROPOSED`, "
        "`CORRECT_AND_CONFIRM`, `REJECT_AND_REPLACE`. The decision must remain `PENDING` until real-human review.\n",
        encoding="utf-8",
    )
    (HUMAN_REVIEW / "case_card.md").write_text(
        f"# F420-0246\n\n- UID: `{candidate['case_uid']}`\n- Category: `{candidate['category']}`\n"
        f"- Difficulty: `{candidate['difficulty']}`\n- Task family: `{candidate['task_family']}`\n"
        f"- Memories: `{len(candidate['memories'])}`\n- Reviewer: `{result['review']['decision']}`\n"
        f"- Auditor: `{result['audit']['auditor_verdict']}`\n- Human decision: `PENDING`\n",
        encoding="utf-8",
    )
    write_json(HUMAN_REVIEW / "concept_preflight_report.json", concepts["report"])
    write_jsonl(HUMAN_REVIEW / "attempt_history.jsonl", result["history"])
    write_json(HUMAN_REVIEW / "reviewer_report.json", result["review"])
    write_json(HUMAN_REVIEW / "auditor_report.json", result["audit"])
    distribution = Counter({2: 191, 3: 218, 4: 70, 5: 0})
    distribution[R.canonical_memory_count(candidate)] += 1
    quota = {
        "base_records": 479,
        "eligible_successors": 1,
        "provisional_records": 480,
        "memory_distribution": {str(key): distribution[key] for key in (2, 3, 4, 5)},
        "target_memory_distribution": {str(key): value for key, value in TARGET_DISTRIBUTION.items()},
        "pair_groups": 72,
        "paired_records": 144,
        "unpaired_records": 276,
        "orphaned_pair_members": 0,
        "target_met": dict(distribution) == TARGET_DISTRIBUTION,
        "core480_locked": False,
    }
    write_json(HUMAN_REVIEW / "quota_preview.json", quota)
    write_checksums(HUMAN_REVIEW)
    source_ok = protected_snapshot() == before
    manifest = {
        "task_id": TASK_ID,
        "task_status": "F420_0246_FINAL_HUMAN_REVIEW_READY",
        "human_review_authority": materialized["report"],
        "factory": {"confirmed_records": 419, "unresolved_slots": 1, "locked": False},
        "f420_0246": {
            "eligible_successor_records": 1,
            "successor_uid": candidate["case_uid"],
            "human_review": "PENDING",
            "target_memory_count": 2,
        },
        "concepts": concepts["report"],
        "reviewer": {
            "decision": result["review"]["decision"],
            "repair_count": result["review"]["repair_pass_count"],
            "added_core_evidence": result["review"]["reviewer_added_core_evidence"],
        },
        "auditor_verdict": result["audit"]["auditor_verdict"],
        "originality_result": "PASS",
        "provisional_core": quota,
        "human_decisions_fabricated": 0,
        "core480_locked": False,
        "factory420_locked": False,
        "long_generated": False,
        "experiments_run": False,
        "source_immutability": "PASS" if source_ok else "FAIL",
    }
    write_yaml(OUTPUT / "manifest.yaml", manifest)
    write_checksums(OUTPUT)
    if not source_ok:
        raise RuntimeError("protected source artifacts changed")
    return manifest


def run_all() -> dict[str, Any]:
    before = protected_snapshot()
    authority = verify_authority()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_json(OUTPUT / "authority/authority_verification.json", {
        "status": "PASS",
        "source_queue_sha256": SOURCE_QUEUE_SHA256,
        "protected_hashes": PROTECTED_HASHES,
        "decision_counts": {"CONFIRM_PROPOSED": 2, "CORRECT_AND_CONFIRM": 0, "REJECT_AND_REPLACE": 1, "PENDING": 0},
        "slot_contract": {
            "slot_id": SLOT,
            "category": authority["spec"]["category"],
            "difficulty": authority["spec"]["difficulty"],
            "split": authority["spec"]["split"],
            "record_kind": authority["spec"]["record_kind"],
            "target_memory_count": authority["spec"]["target_memory_count"],
            "probe_count": len(authority["spec"]["required_probe_names"]),
            "predecessor_uid": authority["contract"]["predecessor_uid"],
            "prior_failed_attempts": authority["contract"]["previous_failed_attempt_count"],
        },
    })
    materialized = materialize(authority)
    concepts = concept_stage(authority, materialized)
    if not concepts["approved"]:
        result = {"eligible": False, "history": [], "blocker": "No concept passed all three novelty judges."}
    else:
        result = author_and_review(authority, materialized, concepts)
    manifest = human_review_package(authority, materialized, concepts, result, before)
    print(json.dumps(manifest, sort_keys=True), flush=True)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("verify", "materialize", "run-all"))
    args = parser.parse_args()
    authority = verify_authority()
    if args.phase == "verify":
        print(json.dumps({
            "status": "PASS",
            "source_queue_sha256": SOURCE_QUEUE_SHA256,
            "slot_id": authority["spec"]["slot_id"],
            "target_memory_count": authority["spec"]["target_memory_count"],
        }, sort_keys=True))
        return 0
    if args.phase == "materialize":
        report = materialize(authority)["report"]
        print(json.dumps(report, sort_keys=True))
        return 0
    run_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
