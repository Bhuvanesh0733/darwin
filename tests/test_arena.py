import asyncio
import http.client
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from darwin.arena.bench import run_variant_benchmark
from darwin.arena.models import CommandResult
from darwin.arena.sandbox import build_restricted_env, resolve_safe_path, run_sandboxed_command
from darwin.arena.sonar import (
    SonarCloudClient,
    measure_local_quality,
    run_bandit_check,
    run_ruff_check,
)


def test_resolve_safe_path_and_env(tmp_path):
    # Test resolve_safe_path
    root = tmp_path / "root"
    root.mkdir()
    child = root / "child.py"
    child.touch()
    assert resolve_safe_path(child, root) == child

    with pytest.raises(ValueError):
        resolve_safe_path(tmp_path / "outside.py", root)

    evil = tmp_path / "root_evil"
    evil.mkdir()
    with pytest.raises(ValueError):
        resolve_safe_path(tmp_path / "root_evil", root)

    # Test build_restricted_env
    env = build_restricted_env(pythonpath_entries=[tmp_path])
    assert env["PYTHONPATH"] == str(tmp_path)


def test_run_sandboxed_command_timeout():
    result = asyncio.run(
        run_sandboxed_command(
            [sys.executable, "-c", "import time; time.sleep(5)"],
            cwd=Path("."),
            allowed_root=Path("."),
            timeout_s=0.1,
        )
    )
    assert result.timed_out is True
    assert result.returncode != 0


def test_run_test_gates_sync_and_holdout(tmp_path, monkeypatch):
    from darwin.arena.models import CommandResult

    mock_run = AsyncMock()
    monkeypatch.setattr("darwin.arena.tests_runner.run_sandboxed_command", mock_run)
    mock_run.return_value = CommandResult(0, "", "", False, 1.0)

    from darwin.arena.tests_runner import run_test_gates

    res = run_test_gates(tmp_path, tmp_path, "targets.toy", 1, require_holdout=False)
    assert res.passed is True


def test_run_variant_benchmark_all_paths(tmp_path, monkeypatch):
    from darwin.arena.models import CommandResult

    corpus = tmp_path / "c.json"
    corpus.write_text("{}")

    with pytest.raises(ValueError):
        run_variant_benchmark(tmp_path, tmp_path, corpus, "bad/mod", runs=0)

    # Valid corpus check
    with patch("darwin.arena.bench.run_sandboxed_command", new_callable=AsyncMock) as mock_run:
        # Case: Valid JSON stdout
        mock_run.return_value = CommandResult(
            0,
            '{"median_ms": 12.5, "min_ms": 10.0, "max_ms": 15.0, "throughput_mb_s": 1.6}',
            "",
            False,
            1.0,
        )
        res = run_variant_benchmark(tmp_path, tmp_path, tmp_path / "corpus.json", "mod", runs=1)
        assert res.median_ms == 12.5

        # Case: Malformed JSON
        mock_run.return_value = CommandResult(0, "bad", "", False, 1.0)
        with pytest.raises(RuntimeError):
            run_variant_benchmark(tmp_path, tmp_path, tmp_path / "corpus.json", "mod", runs=1)


def test_sonar_local_quality_real_and_mocked(tmp_path, monkeypatch):
    clean = tmp_path / "clean.py"
    clean.write_text("def f() -> int:\n    return 1\n")

    res = measure_local_quality(clean, tmp_path)
    assert res.ruff_issues == 0
    assert res.bandit_issues == 0

    mock_run = AsyncMock()
    monkeypatch.setattr("darwin.arena.sonar.run_sandboxed_command", mock_run)

    # run_bandit_check tests
    mock_run.return_value = CommandResult(2, "", "", False, 1.0)
    with pytest.raises(RuntimeError):
        run_bandit_check(clean, tmp_path)

    mock_run.return_value = CommandResult(0, "  ", "", False, 1.0)
    assert run_bandit_check(clean, tmp_path) == []

    mock_run.return_value = CommandResult(0, '{"results": [{"id": 1}]}', "", False, 1.0)
    assert run_bandit_check(clean, tmp_path) == [{"id": 1}]

    # run_ruff_check tests
    mock_run.return_value = CommandResult(0, "  ", "", False, 1.0)
    assert run_ruff_check(clean, tmp_path) == []
    mock_run.return_value = CommandResult(0, "{bad", "", False, 1.0)
    assert run_ruff_check(clean, tmp_path) == []


def test_sonarcloud_client(monkeypatch):
    class MockConnection:
        def __init__(self, host, timeout):
            self.closed = False
            self.host = host
            self.reason = "OK"

        def request(self, method, url, headers=None, body=None):
            self.method = method
            self.url = url
            self.headers = headers

        def getresponse(self):
            return self

        def read(self):
            return b'{"qualityGate": {"status": "OK"}, "measures": []}'

        def close(self):
            self.closed = True

        @property
        def status(self):
            return 200

    monkeypatch.setattr(http.client, "HTTPSConnection", MockConnection)

    # Test fetch_quality_gate
    client = SonarCloudClient(project_key="p", token="tok")
    gate = client.fetch_quality_gate("main")
    assert gate == {"qualityGate": {"status": "OK"}, "measures": []}

    # Test fetch_measures
    measures = client.fetch_measures("main")
    assert measures == {}

    # Unauthenticated
    client_unauth = SonarCloudClient(project_key="p", token=None)
    assert client_unauth.fetch_open_issues("main") == []

    # HTTP 500
    class MockConnection500(MockConnection):
        def __init__(self, host, timeout):
            super().__init__(host, timeout)
            self.reason = "Server Error"

        @property
        def status(self):
            return 500

    monkeypatch.setattr(http.client, "HTTPSConnection", MockConnection500)
    client = SonarCloudClient(project_key="p", token="tok")
    with pytest.raises(RuntimeError):
        client.fetch_quality_gate("main")
