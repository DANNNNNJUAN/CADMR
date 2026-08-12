from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib import request as urlrequest

import pytest

from CADMR_Bench.generation.backends import ApiBackend, CodexDirectBackend, MockBackend
from CADMR_Bench.generation.cli import render_or_generate
from CADMR_Bench.generation.config import GenerationConfig, redact_secrets
from CADMR_Bench.generation.models import GenerationRequest
from CADMR_Bench.generation.registry import get_backend


def _request(request_id: str = "req-1", **metadata: object) -> GenerationRequest:
    return GenerationRequest(
        request_id=request_id,
        task_type="TEST",
        prompt_version="test-v1",
        system_prompt="system",
        user_prompt="user",
        expected_schema={"type": "object"},
        metadata=dict(metadata),
    )


def _args(path: Path, **overrides: object) -> argparse.Namespace:
    values = {
        "backend": "mock",
        "provider": "none",
        "model": "none",
        "output": str(path),
        "batch_size": 1,
        "max_cases": 2,
        "resume": False,
        "dry_run": False,
        "seed": 42,
        "request_log": None,
        "no_network": True,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


def test_backend_selection_is_explicit() -> None:
    assert isinstance(get_backend(GenerationConfig(backend="CODEX_DIRECT")), CodexDirectBackend)
    assert isinstance(get_backend(GenerationConfig(backend="MOCK")), MockBackend)
    with pytest.raises(ValueError, match="CADMR_API_BASE"):
        GenerationConfig.from_env(backend="API", api_base="")


def test_request_serialization_and_codex_direct() -> None:
    request = _request(authored_content={"uid": "direct-1"})
    assert request.to_dict()["request_id"] == "req-1"
    response = CodexDirectBackend().generate(request)
    assert response.backend == "CODEX_DIRECT"
    assert response.parsed_output == {"uid": "direct-1"}
    assert response.input_tokens == response.output_tokens == 0


def test_codex_direct_never_attempts_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(urlrequest, "urlopen", lambda *args, **kwargs: pytest.fail("network called"))
    response = CodexDirectBackend().generate(_request(authored_content={"ok": True}))
    assert response.finish_status == "AUTHORED"


def test_mock_is_deterministic_and_not_release_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(urlrequest, "urlopen", lambda *args, **kwargs: pytest.fail("network called"))
    request = _request()
    first = MockBackend().generate(request).to_dict()
    second = MockBackend().generate(request).to_dict()
    assert first == second
    assert first["parsed_output"]["release_data"] is False
    assert first["validation_status"] == "MOCK_ONLY_NOT_RELEASE_DATA"


def test_api_no_network_fails_before_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(urlrequest, "urlopen", lambda *args, **kwargs: pytest.fail("network called"))
    backend = ApiBackend(
        GenerationConfig(
            backend="API", api_base="https://invalid.example", no_network=True
        )
    )
    with pytest.raises(RuntimeError, match="network generation is disabled"):
        backend.generate(_request())


def test_api_retry_and_malformed_response_are_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []

    class Response:
        def __enter__(self) -> "Response":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self) -> bytes:
            return b'{"choices": []}'

    def fake_urlopen(*args: object, **kwargs: object) -> Response:
        calls.append((args, kwargs))
        return Response()

    monkeypatch.setenv("CADMR_API_KEY", "unit-test-secret")
    monkeypatch.setattr(urlrequest, "urlopen", fake_urlopen)
    backend = ApiBackend(
        GenerationConfig(
            backend="API",
            api_base="https://invalid.example",
            no_network=False,
            confirm_network=True,
            max_retries=1,
        )
    )
    response = backend.generate(_request())
    assert response.finish_status == "ERROR"
    assert response.validation_status == "REJECTED"
    assert response.retry_count == 1
    assert len(calls) == 2


def test_api_timeout_is_bounded_and_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def timed_out(*args: object, **kwargs: object) -> object:
        calls.append((args, kwargs))
        raise TimeoutError("unit-test timeout")

    monkeypatch.setenv("CADMR_API_KEY", "unit-test-secret")
    monkeypatch.setattr(urlrequest, "urlopen", timed_out)
    backend = ApiBackend(
        GenerationConfig(
            backend="API",
            api_base="https://invalid.example",
            no_network=False,
            confirm_network=True,
            max_retries=0,
            request_timeout=0.01,
        )
    )
    response = backend.generate(_request())
    assert response.finish_status == "ERROR"
    assert response.validation_status == "REJECTED"
    assert response.retry_count == 0
    assert len(calls) == 1


def test_dry_run_makes_zero_network_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(urlrequest, "urlopen", lambda *args, **kwargs: pytest.fail("network called"))
    monkeypatch.setenv("CADMR_API_BASE", "https://invalid.example")
    output = tmp_path / "dry.jsonl"
    rows = render_or_generate(
        _args(output, backend="api", dry_run=True, no_network=True, max_cases=1),
        [_request()],
    )
    assert rows[0]["network_calls"] == 0
    assert json.loads(output.read_text())["dry_run"] is True


def test_each_completed_case_is_checkpointed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "checkpoint.jsonl"
    backend = MockBackend()
    calls = 0

    def generate(request: GenerationRequest):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("simulated interruption")
        return backend.generate(request)

    monkeypatch.setattr("CADMR_Bench.generation.cli.get_backend", lambda config: type("B", (), {"generate": staticmethod(generate)})())
    with pytest.raises(RuntimeError, match="simulated interruption"):
        render_or_generate(
            _args(output, max_cases=2),
            [_request("req-1"), _request("req-2")],
        )
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert [row["request_id"] for row in rows] == ["req-1"]


def test_resume_and_partial_batch_recovery(tmp_path: Path) -> None:
    output = tmp_path / "responses.jsonl"
    render_or_generate(_args(output, max_cases=1), [_request("req-1")])
    render_or_generate(
        _args(output, max_cases=2, resume=True),
        [_request("req-1"), _request("req-2")],
    )
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert [row["request_id"] for row in rows] == ["req-1", "req-2"]


def test_secret_redaction(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CADMR_API_KEY", "do-not-log-this")
    redacted = redact_secrets("prefix do-not-log-this suffix")
    assert "do-not-log-this" not in redacted
    assert "<REDACTED:CADMR_API_KEY>" in redacted


def test_all_generation_components_use_common_interface() -> None:
    from CADMR_Bench.generation import generate_distractors
    from CADMR_Bench.generation import generate_semantic_cores
    from CADMR_Bench.generation import package_long_histories
    from CADMR_Bench.generation import review_semantic_safety

    modules = [
        generate_semantic_cores,
        package_long_histories,
        generate_distractors,
        review_semantic_safety,
    ]
    assert all(module.render_or_generate is render_or_generate for module in modules)
