from unittest.mock import AsyncMock, patch

import darwin.arena.models as arena_models
from darwin.arena.evaluator import evaluate_variant
from darwin.arena.tests_runner import run_test_gates
from darwin.config import load_config
from darwin.predator.models import PredatorVerdict


def test_evaluate_variant_predator_test_fail_and_pass(tmp_path, monkeypatch):
    wt = tmp_path / "wt"
    (wt / "targets").mkdir(parents=True)
    repo = tmp_path / "repo"
    repo.mkdir()
    corpus = repo / "c.json"
    corpus.write_text("{}")
    target = wt / "targets" / "toy.py"
    baseline = arena_models.BaselineMetrics(100.0, 20, 10, 1, 0)
    cfg = load_config()

    # Case A: Predator kills
    target.write_text("import json\ndef parse(s):\n    return json.loads(s)\n")
    with patch(
        "darwin.arena.evaluator.judge_variant", return_value=PredatorVerdict(False, "Killed", [])
    ):
        res = evaluate_variant("v1", wt, repo, "targets/toy.py", corpus, baseline, cfg)
        assert res.alive is False
        assert res.predator.alive is False
        assert res.fitness.total == 0.0

    # Case B: Test fail
    target.write_text("def parse(s: str) -> str:\n    return s\n")
    with patch(
        "darwin.arena.evaluator.run_test_gates",
        return_value=arena_models.TestRunResult(False, False, False, False, {}, "fail"),
    ):
        res = evaluate_variant("v1", wt, repo, "targets/toy.py", corpus, baseline, cfg)
        assert res.alive is False
        assert res.predator.alive is True
        assert res.fitness.gates_passed is False

    # Case C: All pass
    with (
        patch(
            "darwin.arena.evaluator.run_test_gates",
            return_value=arena_models.TestRunResult(True, True, True, True, {}, "ok"),
        ),
        patch(
            "darwin.arena.evaluator.run_variant_benchmark",
            return_value=arena_models.BenchmarkResult(25.0, 25.0, 25.0, 25.0, {}),
        ),
    ):
        res = evaluate_variant("v1", wt, repo, "targets/toy.py", corpus, baseline, cfg)
        assert res.alive is True
        assert res.fitness.gates_passed is True
        assert res.fitness.speedup == 4.0
        assert res.fitness.total > 0.0


def test_run_test_gates_sync_and_holdout_branches(tmp_path, monkeypatch):
    from darwin.arena.models import CommandResult

    holdout_dir = tmp_path / ".holdout"
    holdout_dir.mkdir()
    corpus = holdout_dir / "holdout_corpus.json"
    corpus.write_text("{}")

    with patch(
        "darwin.arena.tests_runner.run_sandboxed_command", new_callable=AsyncMock
    ) as mock_run:
        # Case 1: Pass
        mock_run.side_effect = [
            CommandResult(0, "", "", False, 1.0),
            CommandResult(0, "", "", False, 1.0),
            CommandResult(0, '{"passed": 57, "failed": 0}', "", False, 1.0),
        ]
        res = run_test_gates(tmp_path, tmp_path, "targets.tangled_json", 1, require_holdout=True)
        assert res.passed is True
        assert res.holdout_counts == {"passed": 57, "failed": 0}

        # Case 2: Holdout fail count
        mock_run.side_effect = [
            CommandResult(0, "", "", False, 1.0),
            CommandResult(0, "", "", False, 1.0),
            CommandResult(0, '{"passed": 56, "failed": 1}', "", False, 1.0),
        ]
        res = run_test_gates(tmp_path, tmp_path, "targets.tangled_json", 1, require_holdout=True)
        assert res.passed is False
        assert res.holdout_passed is False

        # Case 3: Holdout exit 1
        mock_run.side_effect = [
            CommandResult(0, "", "", False, 1.0),
            CommandResult(0, "", "", False, 1.0),
            CommandResult(1, "", "err", False, 1.0),
        ]
        res = run_test_gates(tmp_path, tmp_path, "targets.tangled_json", 1, require_holdout=True)
        assert res.passed is False
        assert res.holdout_passed is False

        # Case 4: Bad JSON
        mock_run.side_effect = [
            CommandResult(0, "", "", False, 1.0),
            CommandResult(0, "", "", False, 1.0),
            CommandResult(0, "not-json", "", False, 1.0),
        ]
        res = run_test_gates(tmp_path, tmp_path, "targets.tangled_json", 1, require_holdout=True)
        assert res.passed is False
        assert res.holdout_passed is False
