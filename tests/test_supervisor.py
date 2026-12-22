from dataclasses import dataclass, field, replace

import pytest

from darwin.arena.evaluator import EvaluationResult
from darwin.arena.models import FitnessBreakdown, PredatorVerdict
from darwin.breeder.models import BreedSpec
from darwin.orchestrator.ledger import append_event, verify_chain
from darwin.orchestrator.models import ChildProgress
from darwin.orchestrator.state import advance_child_stage, save_state
from darwin.orchestrator.supervisor import (
    escalation_hints,
    init_run_state,
    reconcile_interrupted_run,
    run_evolution_loop,
    run_supervised_generation,
)


@dataclass
class DummyTarget:
    paths: list[str] = field(default_factory=lambda: ["target.py"])


@dataclass
class DummyEvolution:
    survivors: int = 2
    population: int = 1
    crossover_count: int = 0
    tournament_k: int = 1
    concurrency: int = 1


@dataclass
class DummyConfig:
    target: DummyTarget = field(default_factory=DummyTarget)
    evolution: DummyEvolution = field(default_factory=DummyEvolution)


@dataclass
class DummyBaseline:
    median_ms: float = 100.0
    total_complexity: int = 10
    max_function_complexity: int = 5
    ruff_issues: int = 0
    bandit_issues: int = 0


def test_escalation_hints():
    assert escalation_hints(0) == []
    assert escalation_hints(1) == ["cursor slicing", "precompiled regex"]
    assert escalation_hints(2) == ["jump dispatch table", "complexipy <= 8"]
    assert escalation_hints(3) == [
        "C-speed str.find string scanning",
        "chunk escape table",
        "zero extra allocations",
    ]
    assert escalation_hints(5) == [
        "C-speed str.find string scanning",
        "chunk escape table",
        "zero extra allocations",
    ]


def test_init_run_state_dict_and_spec(tmp_path):
    spec_dict = {"variant_id": "v1", "branch_name": "b1", "strategy": "s1"}
    spec_obj = BreedSpec(
        variant_id="v2",
        generation=1,
        child_index=1,
        strategy="s2",
        parent_ids=(),
        parent_branch="base",
        branch_name="b2",
        worktree_path=tmp_path / "wt",
    )
    state = init_run_state("run1", 1, "target", "base", {}, [spec_dict, spec_obj], {}, {})
    assert state.run_id == "run1"
    assert len(state.children) == 2
    assert state.children["v1"].stage == "PLANNED"
    assert state.children["v2"].stage == "PLANNED"


def test_reconcile_interrupted_run(tmp_path, monkeypatch):
    run_dir = tmp_path / "run1"
    run_dir.mkdir()
    worktrees_root = tmp_path / "worktrees"
    worktrees_root.mkdir()

    specs = [
        BreedSpec("g01-c00", 1, 0, "s1", (), "base", "b0", worktrees_root / "run1" / "g01-c00"),
        BreedSpec("g01-c01", 1, 1, "s2", (), "base", "b1", worktrees_root / "run1" / "g01-c01"),
        BreedSpec("g01-c02", 1, 2, "s3", (), "base", "b2", worktrees_root / "run1" / "g01-c02"),
    ]
    state = init_run_state("run1", 1, "target", "base", {}, specs, {}, {})
    state = advance_child_stage(
        state, ChildProgress("g01-c00", "JUDGED", "b0", "s1", True, 0.8, 1.2, 10)
    )
    save_state(state, run_dir / "state.json", run_dir)
    append_event(run_dir / "events.jsonl", run_dir, "started", {})

    removed = []

    async def mock_remove(repo_root, wt_root, allowed, branch_name=None, keep_branch=True):
        if wt_root.name == "g01-c02":
            raise OSError("disk error")
        removed.append(wt_root.name)

    monkeypatch.setattr("darwin.orchestrator.supervisor.remove_worktree_async", mock_remove)

    resumed_state = reconcile_interrupted_run(run_dir, tmp_path, worktrees_root, tmp_path)
    assert resumed_state.resumed_count == 1
    assert "g01-c01" in removed

    ok, count, _ = verify_chain(run_dir / "events.jsonl", run_dir)
    assert ok is True
    assert count == 3


def test_run_supervised_generation_fresh_and_resume(tmp_path):
    run_dir = tmp_path / "run2"
    worktrees_root = tmp_path / "worktrees"
    specs = [
        BreedSpec("g01-c00", 1, 0, "s1", (), "base", "b0", worktrees_root / "run2" / "g01-c00"),
        BreedSpec("g01-c01", 1, 1, "s2", (), "base", "b1", worktrees_root / "run2" / "g01-c01"),
    ]

    executed = []

    def dummy_executor(spec, hints):
        executed.append(spec.variant_id)
        alive = spec.variant_id == "g01-c00"
        return EvaluationResult(
            variant_id=spec.variant_id,
            alive=alive,
            predator=PredatorVerdict(alive, "failed reason" if not alive else "", []),
            tests=None,
            benchmark=None,
            complexity=None,
            quality=None,
            fitness=FitnessBreakdown(0.9 if alive else 0.1, 0.0, 0.0, 0.0, 1.5, alive),
        )

    config = DummyConfig()
    baseline = DummyBaseline()

    state, outcome = run_supervised_generation(
        run_dir=run_dir,
        repo_root=tmp_path,
        worktrees_root=worktrees_root,
        generation=1,
        specs=specs,
        config=config,
        child_executor=dummy_executor,
        allowed_runs_root=tmp_path,
        baseline=baseline,
    )
    assert state.stage == "JUDGED"
    assert len(executed) == 2
    assert outcome.champion is not None

    # Test existing_state matching generation branch
    state_same_gen = replace(state)
    state2, _ = run_supervised_generation(
        run_dir=run_dir,
        repo_root=tmp_path,
        worktrees_root=worktrees_root,
        generation=1,
        specs=specs,
        config=config,
        child_executor=dummy_executor,
        existing_state=state_same_gen,
        allowed_runs_root=tmp_path,
        baseline=baseline,
    )
    assert state2.run_id == state.run_id

    # Resume test: set c01 back to PLANNED
    state_resumed = advance_child_stage(state, replace(state.children["g01-c01"], stage="PLANNED"))
    executed.clear()
    _, _ = run_supervised_generation(
        run_dir=run_dir,
        repo_root=tmp_path,
        worktrees_root=worktrees_root,
        generation=1,
        specs=specs,
        config=config,
        child_executor=dummy_executor,
        existing_state=state_resumed,
        allowed_runs_root=tmp_path,
        baseline=baseline,
    )
    assert "g01-c00" not in executed
    assert "g01-c01" in executed


def test_run_evolution_loop_scenarios(tmp_path, monkeypatch):
    run_dir = tmp_path / "run3"
    worktrees_root = tmp_path / "worktrees"

    def dummy_executor(spec, hints):
        variant_id = spec.get("variant_id") if isinstance(spec, dict) else spec.variant_id
        return EvaluationResult(
            variant_id=variant_id,
            alive=True,
            predator=PredatorVerdict(True, "", []),
            tests=None,
            benchmark=None,
            complexity=None,
            quality=None,
            fitness=FitnessBreakdown(0.95, 0.0, 0.0, 0.0, 1.5, True),
        )

    config = DummyConfig()
    baseline = DummyBaseline()

    final_state = run_evolution_loop(
        run_dir=run_dir,
        repo_root=tmp_path,
        worktrees_root=worktrees_root,
        config=config,
        max_generations=2,
        time_budget_hours=1.0,
        baseline=baseline,
        artifacts_root=tmp_path / "artifacts",
        corpus_path=tmp_path / "corpus",
        child_executor=dummy_executor,
        allowed_runs_root=tmp_path,
    )
    assert final_state.stage == "COMPLETED"

    completed_state = run_evolution_loop(
        run_dir=run_dir,
        repo_root=tmp_path,
        worktrees_root=worktrees_root,
        config=config,
        max_generations=2,
        time_budget_hours=1.0,
        baseline=baseline,
        artifacts_root=tmp_path / "artifacts",
        corpus_path=tmp_path / "corpus",
        child_executor=dummy_executor,
        allowed_runs_root=tmp_path,
    )
    assert completed_state.stage == "COMPLETED"

    run_dir_zero = tmp_path / "run_zero"
    zero_state = run_evolution_loop(
        run_dir=run_dir_zero,
        repo_root=tmp_path,
        worktrees_root=worktrees_root,
        config=config,
        max_generations=1,
        time_budget_hours=0.0,
        baseline=baseline,
        artifacts_root=tmp_path / "artifacts",
        corpus_path=tmp_path / "corpus",
        child_executor=dummy_executor,
        allowed_runs_root=tmp_path,
    )
    assert zero_state.stage == "COMPLETED"

    run_dir_interrupt = tmp_path / "run_interrupt"
    run_dir_interrupt.mkdir()
    specs = [
        BreedSpec(
            "g01-c00", 1, 0, "s1", (), "base", "b0", worktrees_root / "run_interrupt" / "g01-c00"
        ),
        BreedSpec(
            "g01-c01", 1, 1, "s2", (), "base", "b1", worktrees_root / "run_interrupt" / "g01-c01"
        ),
    ]
    st = init_run_state(
        "run_interrupt", 1, "target.py", "base", {}, specs, {"ancestor": "base"}, {}
    )
    st = advance_child_stage(st, ChildProgress("g01-c00", "JUDGED", "b0", "s1", True, 0.9, 1.0, 5))
    save_state(st, run_dir_interrupt / "state.json", run_dir_interrupt)
    append_event(run_dir_interrupt / "events.jsonl", run_dir_interrupt, "started", {})

    async def mock_remove(*args, **kwargs):
        raise OSError("cleanup error")

    monkeypatch.setattr("darwin.orchestrator.supervisor.remove_worktree_async", mock_remove)

    resumed_final = run_evolution_loop(
        run_dir=run_dir_interrupt,
        repo_root=tmp_path,
        worktrees_root=worktrees_root,
        config=config,
        max_generations=1,
        time_budget_hours=1.0,
        baseline=baseline,
        artifacts_root=tmp_path / "artifacts",
        corpus_path=tmp_path / "corpus",
        child_executor=dummy_executor,
        allowed_runs_root=tmp_path,
    )
    assert resumed_final.stage == "COMPLETED"

    with pytest.raises(ValueError):
        run_evolution_loop(
            run_dir=tmp_path / "../outside",
            repo_root=tmp_path,
            worktrees_root=worktrees_root,
            config=config,
            max_generations=1,
            time_budget_hours=1.0,
            baseline=baseline,
            artifacts_root=tmp_path / "artifacts",
            corpus_path=tmp_path / "corpus",
            child_executor=dummy_executor,
            allowed_runs_root=tmp_path,
        )


def test_reconstruct_pending_specs_returns_breedspec(tmp_path):
    from darwin.orchestrator.models import ChildProgress, RunState
    from darwin.orchestrator.supervisor import _reconstruct_pending_specs

    # Mock RunState
    worktrees_root = tmp_path / "worktrees"
    run_id = "run1"

    child1 = ChildProgress("v1", "PLANNED", "b1", "s1")
    children = {"v1": child1}
    state = RunState(
        run_id=run_id,
        generation=1,
        stage="PLANNED",
        target_rel_path="target",
        base_branch="base",
        children=children,
        parent_branches={"base": "base", "v0": "b0"},
        survivor_ids=[],
        champion_id=None,
        best_fitness=0.5,
        plateau_count=0,
        strategy_stats={},
        started_utc="",
        updated_utc="",
    )

    specs = _reconstruct_pending_specs(state, worktrees_root, "base")
    assert len(specs) == 1
    assert isinstance(specs[0], BreedSpec)
    assert hasattr(specs[0], "is_crossover")
    assert specs[0].parent_branch == "b0"


def test_supervised_generation_non_executor(tmp_path, monkeypatch):
    run_dir = tmp_path / "run_non_exec"
    worktrees_root = tmp_path / "worktrees"
    specs = [
        BreedSpec(
            "g01-c00", 1, 0, "s1", (), "base", "b0", worktrees_root / "run_non_exec" / "g01-c00"
        ),
    ]

    async def mock_run_single_child(*args, **kwargs):
        return None, EvaluationResult(
            variant_id="g01-c00",
            alive=True,
            predator=PredatorVerdict(True, "", []),
            tests=None,
            benchmark=None,
            complexity=None,
            quality=None,
            fitness=FitnessBreakdown(0.9, 0.0, 0.0, 0.0, 1.0, True),
        )

    monkeypatch.setattr(
        "darwin.orchestrator.supervisor.run_single_child_async", mock_run_single_child
    )

    config = DummyConfig()
    baseline = DummyBaseline()

    state, outcome = run_supervised_generation(
        run_dir=run_dir,
        repo_root=tmp_path,
        worktrees_root=worktrees_root,
        generation=1,
        specs=specs,
        config=config,
        child_executor=None,
        allowed_runs_root=tmp_path,
        baseline=baseline,
    )
    assert state.stage == "JUDGED"
    assert outcome.champion is not None
