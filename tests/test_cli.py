import pytest

from darwin.cli import main
from darwin.orchestrator.models import RunState
from darwin.orchestrator.state import save_state


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    captured = capsys.readouterr()
    assert "0.1.0" in captured.out or "0.1.0" in captured.err


def test_config_cmd(capsys):
    assert main(["config"]) == 0
    captured = capsys.readouterr()
    assert '"population"' in captured.out


def test_config_cmd_missing_path(capsys):
    assert main(["config", "--path", "missing.toml"]) == 1
    captured = capsys.readouterr()
    assert "Error" in captured.err


def test_no_args():
    assert main([]) == 0


def test_verify_chain_cmd(tmp_path, capsys):
    # Test invalid chain
    events = tmp_path / "events.jsonl"
    events.write_text(
        '{"seq":0,"utc":"","ist":"","prev_sha256":"","event":"EV","payload":{},"sha256":"bad"}\n',
        encoding="utf-8",
    )
    assert main(["verify-chain", "--events", str(events), "--root", str(tmp_path)]) == 1

    # Test valid chain (empty)
    events_valid = tmp_path / "events_valid.jsonl"
    events_valid.touch()
    assert main(["verify-chain", "--events", str(events_valid), "--root", str(tmp_path)]) == 0

    # Test invalid path
    assert main(["verify-chain", "--events", "nonexistent.jsonl", "--root", str(tmp_path)]) == 1
    captured = capsys.readouterr()
    assert "Error" in captured.err


def test_reconcile_cmd(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    run_dir = tmp_path / "runs" / "test-run"
    run_dir.mkdir(parents=True)

    state = RunState(
        run_id="test-run",
        generation=1,
        stage="PLANNED",
        target_rel_path="src/app.py",
        base_branch="main",
        children={},
        parent_branches={},
        survivor_ids=[],
        champion_id=None,
        best_fitness=0.5,
        plateau_count=0,
        strategy_stats={},
        started_utc="2026-12-20T12:00:00Z",
        updated_utc="2026-12-20T12:00:00Z",
    )
    save_state(state, run_dir / "state.json", run_dir)

    # Valid reconcile
    assert main(["reconcile", "--run-dir", str(run_dir)]) == 0
    captured = capsys.readouterr()
    assert "test-run" in captured.out

    # Error on missing dir
    assert main(["reconcile", "--run-dir", str(tmp_path / "nonexistent")]) == 1
    captured = capsys.readouterr()
    assert "Error" in captured.err


def test_evolve_cmd(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    # Write a minimal darwin.toml
    (tmp_path / "darwin.toml").write_text(
        '[target]\npaths=["src/app.py"]\ntest_command="pytest"\nbench_command="pytest"\noracle="json"\nbanned_imports=[]\n[evolution]\npopulation=12\nsurvivors=6\nconcurrency=3\ntournament_k=3\ncrossover_count=2\nplateau_generations=8\ntime_budget_hours=8.0\n[fitness]\nspeed_weight=0.5\ncomplexity_weight=0.3\nsonar_weight=0.2\n',
        encoding="utf-8",
    )

    from darwin.orchestrator.models import RunState

    def mock_run_evolution_loop(**kwargs):
        return RunState(
            run_id="evolve-run",
            generation=1,
            stage="COMPLETED",
            target_rel_path="src/app.py",
            base_branch="main",
            children={},
            parent_branches={},
            survivor_ids=[],
            champion_id="c1",
            best_fitness=0.9,
            plateau_count=0,
            strategy_stats={},
            started_utc="2026-12-20T12:00:00Z",
            updated_utc="2026-12-20T12:00:00Z",
        )

    monkeypatch.setattr("darwin.cli.run_evolution_loop", mock_run_evolution_loop)

    baseline_file = tmp_path / "baseline.json"
    baseline_file.write_text(
        '{"median_ms":100.0,"throughput_mb_s":1.0,"total_complexity":10,"max_function_complexity":5,"loc":100,"ruff_issues":0,"bandit_issues":0}',
        encoding="utf-8",
    )

    # Valid evolve
    assert main(["evolve", "--run-id", "evolve-run", "--baseline", str(baseline_file)]) == 0

    # Invalid path
    assert main(["evolve", "--run-id", "evolve-run", "--baseline", "missing.json"]) == 1
    captured = capsys.readouterr()
    assert "Error" in captured.err


def test_path_traversal_errors(capsys):
    assert main(["config", "--path", "../../../etc/passwd"]) == 1
    captured = capsys.readouterr()
    assert "Error" in captured.err
