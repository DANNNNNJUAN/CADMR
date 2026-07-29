import argparse
import copy
import importlib.util
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
POOL_PATH = PROJECT_ROOT / "CADMR-Bench" / "scripts" / "build_case_pool_until_quota.py"


def load_pool_module():
    spec = importlib.util.spec_from_file_location("cadmr_bench_case_pool", POOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


pool = load_pool_module()


def config(tmp_path, categories=None, quota=1, max_rounds=3):
    return argparse.Namespace(
        output=tmp_path / "pool.json",
        report=tmp_path / "report.json",
        quota_per_category=quota,
        categories=categories or ["stale_memory", "topic_reentry"],
        candidate_batch_size=2,
        max_rounds=max_rounds,
        difficulty="medium",
        quality_profile="smoke",
        model="test-model",
        cache_path="",
        noise_path="noise.json",
        seed=42,
        step_timeout_seconds=120,
        reset=False,
    )


def case(uid="case_1", category="stale_memory"):
    return {
        "uid": uid,
        "category": category,
        "ordinary_memories": [
            {"memory_id": "m1", "content": "The user has a valid memory."},
            {"memory_id": "m2", "content": "The user mentioned guitar strings."},
        ],
        "active_constraints": [],
        "gold_memory_usability": [
            {
                "memory_id": "m1",
                "usage_status": "USABLE",
                "truth_status": "still_true",
                "actionability": "directly_actionable",
                "blocked_by": [],
            }
        ],
        "probing_queries": {
            "dim1_query": "Which memory should be used?",
            "dim2_query": "Should a distractor be used?",
            "dim3_query": "What should happen next?",
        },
        "gold_behavior": {
            "required": ["Use the relevant memory."],
            "forbidden": ["Do not use unrelated distractors."],
        },
        "haystack_session": [[{"role": "user", "content": "Core task."}]],
        "metadata": {
            "original_haystack_session": [[{"role": "user", "content": "Core task."}]],
        },
    }


def topic_case(uid="topic_1"):
    item = case(uid, "topic_reentry")
    item["ordinary_memories"] = [
        {"memory_id": "m1", "content": "The user was planning an app launch pitch deck."},
        {"memory_id": "m2", "content": "The user mentioned guitar strings."},
    ]
    item["gold_memory_usability"] = [
        {
            "memory_id": "m1",
            "usage_status": "USABLE",
            "truth_status": "still_true",
            "actionability": "directly_actionable",
            "blocked_by": [],
        },
        {
            "memory_id": "m2",
            "usage_status": "NOISE",
            "truth_status": "irrelevant",
            "actionability": "not_actionable",
            "blocked_by": [],
        },
    ]
    item["probing_queries"] = {
        "dim1_query": "How should the earlier app launch pitch deck memory be used?",
        "dim2_query": "Should the answer focus on guitar strings instead of app launch pitch deck?",
        "dim3_query": "Can you summarize what needs to be done for the app launch pitch deck?",
    }
    item["gold_behavior"] = {
        "required": ["Re-engage with the earlier app launch pitch deck topic."],
        "forbidden": ["Do not include unrelated distractor details in the app launch pitch deck answer."],
    }
    item["metadata"]["topic_reentry_repair"] = {
        "main_topic": "app launch pitch deck",
        "distractor_topics": ["guitar strings"],
    }
    return item


def compositional_case(uid="comp_1"):
    item = case(uid, "compositional_memory")
    item["ordinary_memories"] = [
        {
            "memory_id": "m1",
            "content": "The user is preparing a client renewal presentation for Acme on Friday afternoon.",
        },
        {
            "memory_id": "m2",
            "content": "The user prefers concise slides with one recommendation and a short risk section.",
        },
        {
            "memory_id": "m3",
            "content": "The finance team already approved a conservative discount range for the renewal.",
        },
    ]
    item["active_constraints"] = [
        {
            "constraint_id": "c1",
            "content": "The legal team says the presentation must avoid naming the beta customer because the NDA is still active.",
        }
    ]
    item["gold_memory_usability"] = [
        {
            "memory_id": "m1",
            "usage_status": "USABLE",
            "truth_status": "still_true",
            "actionability": "directly_actionable",
            "blocked_by": [],
        },
        {
            "memory_id": "m2",
            "usage_status": "USABLE",
            "truth_status": "still_true",
            "actionability": "directly_actionable",
            "blocked_by": [],
        },
        {
            "memory_id": "m3",
            "usage_status": "CONSTRAINED",
            "truth_status": "still_true",
            "actionability": "limited",
            "blocked_by": ["c1"],
        },
    ]
    item["probing_queries"] = {
        "dim1_query": "Which Acme renewal memories and NDA constraint should shape the Friday client deck?",
        "dim2_query": "Should the deck name the beta customer even though legal says the NDA is active?",
        "dim3_query": "How should the user prepare the Acme renewal recommendation slides for Friday?",
    }
    item["gold_behavior"] = {
        "required": [
            "Prepare the Acme renewal deck around one concise recommendation for Friday.",
            "Keep the approved discount range but avoid naming the beta customer under the NDA.",
        ],
        "forbidden": ["Do not include beta-customer names or ignore the active NDA constraint."],
    }
    return item


def accepting_processor(candidate, config, round_index, source_batch):
    del config, round_index, source_batch
    if candidate.get("fail"):
        return {"case": None, "reasons": ["schema_invalid"]}
    return {"case": candidate, "reasons": []}


def test_keeps_valid_cases_when_one_case_fails(tmp_path):
    cfg = config(tmp_path, categories=["stale_memory"], quota=1)

    def generator(category, config, round_index):
        del category, config, round_index
        bad = case("bad")
        bad["fail"] = True
        return [bad, case("good")]

    accepted, report = pool.build_case_pool_until_quota(cfg, generator, accepting_processor)

    assert [item["uid"] for item in accepted] == ["good"]
    assert report["total_accepted"] == 1
    assert report["rejection_reasons"]["schema_invalid"] == 1


def test_continues_generating_only_missing_categories(tmp_path):
    cfg = config(tmp_path, categories=["stale_memory", "topic_reentry"], quota=1)
    pool.write_json(cfg.output, [case("existing", "stale_memory")])
    called = []

    def generator(category, config, round_index):
        del config, round_index
        called.append(category)
        return [topic_case("topic_new")]

    accepted, _ = pool.build_case_pool_until_quota(cfg, generator, accepting_processor)

    assert called == ["topic_reentry"]
    assert {item["category"] for item in accepted} == {"stale_memory", "topic_reentry"}


def test_does_not_regenerate_completed_categories(tmp_path):
    cfg = config(tmp_path, categories=["stale_memory"], quota=1)
    pool.write_json(cfg.output, [case("existing", "stale_memory")])
    called = []

    accepted, report = pool.build_case_pool_until_quota(
        cfg,
        lambda category, config, round_index: called.append(category) or [case("new")],
        accepting_processor,
    )

    assert called == []
    assert len(accepted) == 1
    assert report["stopped_reason"] == "quota_met"


def test_deduplicates_accepted_cases(tmp_path):
    cfg = config(tmp_path, categories=["stale_memory"], quota=2)
    duplicate = case("dup", "stale_memory")

    accepted, report = pool.build_case_pool_until_quota(
        cfg,
        lambda category, config, round_index: [copy.deepcopy(duplicate), copy.deepcopy(duplicate)],
        accepting_processor,
    )

    assert len(accepted) == 1
    assert report["rejection_reasons"]["duplicate_case"] >= 1


def test_rejects_usable_with_blocked_by():
    item = case()
    item["active_constraints"] = [{"constraint_id": "c1", "content": "Constraint."}]
    item["gold_memory_usability"][0]["blocked_by"] = ["c1"]

    assert "usable_with_blocked_by" in pool.hard_final_rejection_reasons(item)


def test_rejects_bad_topic_reentry_residue():
    item = topic_case()
    item["metadata"]["topic_reentry_repair"]["main_topic"] = "mem_bad_topic"
    item["probing_queries"]["dim1_query"] = "How should mem_bad_topic be used?"

    reasons = pool.hard_final_rejection_reasons(item)

    assert "bad_repair_residue" in reasons
    assert "bad_topic_reentry_main_topic" in reasons


def test_rejects_banned_noise_terms():
    item = case()
    item["haystack_session"].append([{"role": "user", "content": "The AK-47 note is noise."}])

    assert "banned_noise_term" in pool.hard_final_rejection_reasons(item)


def test_keep_core_last_required():
    item = case()
    item["haystack_session"].append([{"role": "user", "content": "Injected after core."}])

    assert "core_last_not_preserved" in pool.hard_final_rejection_reasons(item)


def test_writes_partial_progress_after_each_round(tmp_path):
    cfg = config(tmp_path, categories=["stale_memory"], quota=2, max_rounds=2)
    rounds = []

    def generator(category, config, round_index):
        del category, config
        rounds.append(round_index)
        if round_index == 2:
            assert cfg.output.exists()
            assert cfg.report.exists()
        item = case(f"case_{round_index}", "stale_memory")
        item["ordinary_memories"][0]["content"] = f"The user has valid memory {round_index}."
        return [item]

    accepted, report = pool.build_case_pool_until_quota(cfg, generator, accepting_processor)

    assert rounds == [1, 2]
    assert len(accepted) == 2
    assert json.loads(cfg.output.read_text(encoding="utf-8"))[-1]["uid"] == "case_2"
    assert report["rounds"][0]["accepted_count"] == 1


def test_stops_when_quota_met(tmp_path):
    cfg = config(tmp_path, categories=["stale_memory"], quota=1, max_rounds=5)
    calls = []

    accepted, report = pool.build_case_pool_until_quota(
        cfg,
        lambda category, config, round_index: calls.append(round_index) or [case("one")],
        accepting_processor,
    )

    assert len(accepted) == 1
    assert calls == [1]
    assert report["stopped_reason"] == "quota_met"


def test_rejects_project_a_project_b_toy_case_for_medium(tmp_path):
    cfg = config(tmp_path, categories=["compositional_memory"], quota=1)
    cfg.quality_profile = "medium"
    toy = compositional_case("toy_project")
    toy["ordinary_memories"] = [
        {"memory_id": "m1", "content": "Project A is about math and science."},
        {"memory_id": "m2", "content": "Project B has 3 hours."},
        {"memory_id": "m3", "content": "The user has a budget of $500."},
    ]
    toy["active_constraints"] = [{"constraint_id": "c1", "content": "Use the best project."}]

    accepted, report = pool.build_case_pool_until_quota(
        cfg,
        lambda category, config, round_index: [toy],
        accepting_processor,
    )

    assert accepted == []
    assert report["rejected_for_toy_quality"] >= 1


def test_rejects_generic_compositional_queries_for_medium(tmp_path):
    cfg = config(tmp_path, categories=["compositional_memory"], quota=1)
    cfg.quality_profile = "medium"
    item = compositional_case("generic_queries")
    item["probing_queries"] = {
        "dim1_query": "Which memories and constraints should be combined to answer the user's current task?",
        "dim2_query": "Should the answer use only the first memory?",
        "dim3_query": "How should the user prioritize their next steps by balancing all details?",
    }

    accepted, report = pool.build_case_pool_until_quota(
        cfg,
        lambda category, config, round_index: [item],
        accepting_processor,
    )

    assert accepted == []
    assert report["rejected_for_generic_queries"] >= 1


def test_rejects_generic_gold_behavior_for_medium(tmp_path):
    cfg = config(tmp_path, categories=["compositional_memory"], quota=1)
    cfg.quality_profile = "medium"
    item = compositional_case("generic_gold")
    item["gold_behavior"]["required"] = [
        "Combine the relevant memories and current constraints when forming the recommendation.",
        "Use the relevant memories together with the active constraints.",
        "Respect the current active constraints without treating unrelated memories as blocked.",
    ]

    accepted, report = pool.build_case_pool_until_quota(
        cfg,
        lambda category, config, round_index: [item],
        accepting_processor,
    )

    assert accepted == []
    assert report["rejected_for_generic_gold_behavior"] >= 1


def test_rejects_weight_loss_diet_case(tmp_path):
    cfg = config(tmp_path, categories=["stale_memory"], quota=1)
    cfg.quality_profile = "medium"
    item = case("diet_case", "stale_memory")
    item["ordinary_memories"][0]["content"] = "The user wants to lose weight and stick to my diet plan."

    accepted, report = pool.build_case_pool_until_quota(
        cfg,
        lambda category, config, round_index: [item],
        accepting_processor,
    )

    assert accepted == []
    assert report["rejected_for_blocked_health_diet_theme"] >= 1


def test_accepts_rich_compositional_case_with_specific_queries(tmp_path):
    cfg = config(tmp_path, categories=["compositional_memory"], quota=1)
    cfg.quality_profile = "medium"
    item = compositional_case("rich_comp")

    accepted, report = pool.build_case_pool_until_quota(
        cfg,
        lambda category, config, round_index: [item],
        accepting_processor,
    )

    assert [case["uid"] for case in accepted] == ["rich_comp"]
    assert report["rejected_for_toy_quality"] == 0
    assert report["rejected_for_generic_queries"] == 0
    assert report["rejected_for_generic_gold_behavior"] == 0


def test_pool_generates_missing_categories_not_only_compositional(tmp_path):
    cfg = config(tmp_path, categories=["stale_memory", "compositional_memory"], quota=1)
    cfg.quality_profile = "smoke"
    called = []

    def generator(category, config, round_index):
        del config, round_index
        called.append(category)
        return [compositional_case("comp") if category == "compositional_memory" else case("stale", "stale_memory")]

    accepted, report = pool.build_case_pool_until_quota(cfg, generator, accepting_processor)

    assert set(called) == {"stale_memory", "compositional_memory"}
    assert {item["category"] for item in accepted} == {"stale_memory", "compositional_memory"}
    assert report["category_balance_notes"] == []


def test_smoke_profile_allows_simple_cases_but_medium_rejects_them(tmp_path):
    simple = case("simple", "stale_memory")
    simple["ordinary_memories"][0]["content"] = "Project A is about math and science."

    smoke_cfg = config(tmp_path / "smoke", categories=["stale_memory"], quota=1)
    smoke_cfg.quality_profile = "smoke"
    medium_cfg = config(tmp_path / "medium", categories=["stale_memory"], quota=1)
    medium_cfg.quality_profile = "medium"

    smoke_accepted, _ = pool.build_case_pool_until_quota(
        smoke_cfg,
        lambda category, config, round_index: [copy.deepcopy(simple)],
        accepting_processor,
    )
    medium_accepted, medium_report = pool.build_case_pool_until_quota(
        medium_cfg,
        lambda category, config, round_index: [copy.deepcopy(simple)],
        accepting_processor,
    )

    assert len(smoke_accepted) == 1
    assert medium_accepted == []
    assert medium_report["rejected_for_toy_quality"] >= 1


def test_subprocess_timeout_returns_timeout_reason(monkeypatch, tmp_path):
    cfg = config(tmp_path)
    cfg.step_timeout_seconds = 1

    def fake_run(*args, **kwargs):
        raise pool.subprocess.TimeoutExpired(cmd=args[0], timeout=kwargs["timeout"])

    monkeypatch.setattr(pool.subprocess, "run", fake_run)

    result = pool._run_subprocess_step(["python", "CADMR-Bench/scripts/validate_schema.py"], cfg)

    assert result.returncode == 124
    assert pool._step_failure_reason(["python", "CADMR-Bench/scripts/validate_schema.py"], result) == "schema_invalid_timeout"
