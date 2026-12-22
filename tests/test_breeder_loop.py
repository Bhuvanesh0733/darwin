from unittest.mock import MagicMock

from darwin.arena.models import (
    BenchmarkResult,
    ComplexityResult,
    EvaluationResult,
    FitnessBreakdown,
    PredatorVerdict,
    QualityResult,
)
from darwin.breeder.breeder import format_parent_summary, run_generation, update_strategy_stats
from darwin.breeder.models import BreedResult, StrategyStats


def test_format_parent_summary_and_update_stats():
    # Test format_parent_summary
    baseline = MagicMock()
    baseline.median_ms = 100.0
    baseline.total_complexity = 50
    baseline.max_function_complexity = 10
    baseline.ruff_issues = 2
    baseline.bandit_issues = 0

    # None case
    assert "Baseline: 100.0ms" in format_parent_summary(None, baseline)

    # Real case
    res = MagicMock(spec=EvaluationResult)
    res.variant_id = "v1"
    res.benchmark = MagicMock(spec=BenchmarkResult)
    res.benchmark.median_ms = 50.0
    res.complexity = MagicMock(spec=ComplexityResult)
    res.complexity.total_complexity = 40
    res.quality = MagicMock(spec=QualityResult)
    res.quality.ruff_issues = 1
    res.quality.bandit_issues = 0
    res.fitness = MagicMock(spec=FitnessBreakdown)
    res.fitness.speedup = 2.0
    res.fitness.total = 0.8

    summary = format_parent_summary(res, baseline)
    assert "Parent v1" in summary
    assert "Speedup 2.00x" in summary

    # Test update_strategy_stats
    stats = {"s1": StrategyStats(1, 0, 0.0)}
    new_stats = update_strategy_stats(stats, "s1", True, 0.5)
    assert new_stats["s1"].attempts == 2
    assert new_stats["s1"].survivors == 1
    assert new_stats["s1"].total_reward == 0.5
    assert stats["s1"].attempts == 1  # Immutable test


def test_run_generation_mixed_outcomes(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    wt_root = tmp_path / "wt"
    artifacts_root = tmp_path / "art"
    corpus = repo_root / "corpus.json"
    corpus.write_text("{}")

    config = MagicMock()
    config.evolution.population = 3
    config.evolution.survivors = 2
    config.evolution.concurrency = 2
    config.evolution.crossover_count = 1
    config.evolution.tournament_k = 2
    config.target.paths = ["target.py"]

    parent_pool = [
        EvaluationResult(
            "p1",
            True,
            PredatorVerdict(True, "", []),
            None,
            None,
            None,
            None,
            FitnessBreakdown(0.9, 0, 0, 0, 0, True),
        ),
        EvaluationResult(
            "p2",
            True,
            PredatorVerdict(True, "", []),
            None,
            None,
            None,
            None,
            FitnessBreakdown(0.8, 0, 0, 0, 0, True),
        ),
    ]
    parent_branches = {"p1": "evo/r/p1", "p2": "evo/r/p2"}
    strategy_stats = {}

    # Mocks
    async def mock_ensure_worktree(*args, **kwargs):
        pass

    async def mock_read_branch(*args, **kwargs):
        return "def f(): pass"

    async def mock_run_tirion(*args, **kwargs):
        # Check success logic inside
        return BreedResult(success=True, spec=MagicMock(), error=None, artifacts={})

    async def mock_list_changed(*args, **kwargs):
        return ["target.py"]

    async def mock_commit(*args, **kwargs):
        pass

    remove_calls = []

    async def mock_remove(*args, **kwargs):
        remove_calls.append(kwargs.get("keep_branch"))

    def mock_eval(*args, **kwargs):
        variant_id = args[0]
        if variant_id == "g00-c00":  # Success
            return EvaluationResult(
                "g00-c00",
                True,
                PredatorVerdict(True, "", []),
                None,
                BenchmarkResult(50, 0, 0, 0, {}),
                ComplexityResult(10, 0, 0, {}),
                QualityResult(0, 0, 0, True, "", []),
                FitnessBreakdown(0.88, 0, 0, 0, 0, True),
            )
        if variant_id == "g00-c01":  # Fail (Mutation failed in Tirion)
            return None  # This should be handled by failed eval logic
        if variant_id == "g00-c02":  # Kill (alive=False)
            return EvaluationResult(
                "g00-c02",
                False,
                PredatorVerdict(False, "killed", []),
                None,
                None,
                None,
                None,
                FitnessBreakdown(0.0, 0, 0, 0, 0, False),
            )

    # Inject mocks
    monkeypatch.setattr("darwin.breeder.breeder.ensure_worktree_async", mock_ensure_worktree)
    monkeypatch.setattr("darwin.breeder.breeder.read_branch_file_async", mock_read_branch)
    monkeypatch.setattr("darwin.breeder.breeder.run_tirion_mutation_async", mock_run_tirion)
    monkeypatch.setattr("darwin.breeder.breeder.list_changed_files_async", mock_list_changed)
    monkeypatch.setattr("darwin.breeder.breeder.commit_worktree_changes_async", mock_commit)
    monkeypatch.setattr("darwin.breeder.breeder.remove_worktree_async", mock_remove)
    monkeypatch.setattr("darwin.breeder.breeder.evaluate_variant", mock_eval)

    # Actually need to override the fail case in mock_run_tirion
    async def mock_run_tirion_mixed(*args, **kwargs):
        spec = args[0]
        if spec.child_index == 1:
            return BreedResult(spec, False, "s1", 0.1, 100, 100, 0.01, [], error="timeout")
        return BreedResult(spec, True, "s1", 0.1, 100, 100, 0.01, ["target.py"])

    monkeypatch.setattr("darwin.breeder.breeder.run_tirion_mutation_async", mock_run_tirion_mixed)

    outcome = run_generation(
        0,
        "run1",
        parent_pool,
        parent_branches,
        strategy_stats,
        repo_root,
        wt_root,
        artifacts_root,
        corpus,
        MagicMock(),
        config,
        MagicMock(),
    )

    assert len(outcome.breed_results) == 3
    assert len(outcome.survivors) == 1
    assert outcome.champion.variant_id == "g00-c00"
    assert sum(s.attempts for s in outcome.strategy_stats.values()) == 3
