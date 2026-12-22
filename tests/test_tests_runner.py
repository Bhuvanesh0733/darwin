import asyncio
from unittest.mock import AsyncMock, patch

from darwin.arena.tests_runner import module_name_from_path


def test_module_name_from_path():
    assert module_name_from_path("targets/tangled_json.py") == "targets.tangled_json"
    assert module_name_from_path("targets/spy.py") == "targets.spy"
    assert module_name_from_path("targets\\a.py") == "targets.a"


def test_run_test_gates(tmp_path):
    # Mocking run_sandboxed_command
    with patch(
        "darwin.arena.tests_runner.run_sandboxed_command", new_callable=AsyncMock
    ) as mock_run:
        # Gate A fails
        mock_run.return_value.returncode = 1
        mock_run.return_value.stderr = "Gate A failed"

        from darwin.arena.tests_runner import _run_test_gates_async

        result = asyncio.run(
            _run_test_gates_async(tmp_path, tmp_path, "targets.tangled_json", 1, False, 60.0)
        )
        assert result.passed is False
        assert result.public_passed is False

        # Gate A passes, Gate B fails
        mock_run.side_effect = [
            type("obj", (object,), {"returncode": 0}),
            type("obj", (object,), {"returncode": 1, "stderr": "Gate B failed"}),
        ]
        result = asyncio.run(
            _run_test_gates_async(tmp_path, tmp_path, "targets.tangled_json", 1, False, 60.0)
        )
        assert result.passed is False
        assert result.public_passed is True
        assert result.fuzz_passed is False

        # require_holdout=True missing file
        # reset side_effect for holdout test
        mock_run.side_effect = [
            type("obj", (object,), {"returncode": 0}),
            type("obj", (object,), {"returncode": 0}),
        ]
        result = asyncio.run(
            _run_test_gates_async(tmp_path, tmp_path, "targets.tangled_json", 1, True, 60.0)
        )
        assert result.holdout_passed is False
