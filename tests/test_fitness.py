from pathlib import Path

from darwin.arena.fitness import compute_fitness, load_baseline, pareto_front
from darwin.arena.models import (
    BaselineMetrics,
    BenchmarkResult,
    ComplexityResult,
    EvaluationResult,
    FitnessBreakdown,
    QualityResult,
)
from darwin.config import FitnessConfig
from darwin.predator.models import PredatorVerdict


def test_load_baseline_real_and_tmp(tmp_path):
    # Load real baseline
    baseline = load_baseline(Path("runs/baseline.json"), allowed_root=Path("."))
    assert baseline.median_ms > 0

    # Write temp JSON
    tmp_baseline = tmp_path / "baseline.json"
    tmp_baseline.write_text(
        '{"median_ms": 50.0, "total_complexity": 10, "max_function_complexity": 2, "ruff_issues": 1, "bandit_issues": 0}'
    )

    loaded = load_baseline(tmp_baseline, allowed_root=tmp_path)
    assert loaded.median_ms == 50.0


def test_compute_fitness_all_branches():
    # Base case: gates failed or missing data
    f1 = compute_fitness(
        gates_passed=False,
        benchmark=None,
        complexity=None,
        quality=None,
        baseline=None,
        weights=FitnessConfig(0.5, 0.3, 0.2),
    )
    assert f1.gates_passed is False
    assert f1.total == 0.0

    # Zero complexity/issues case
    baseline = BaselineMetrics(
        median_ms=100.0,
        total_complexity=20,
        max_function_complexity=10,
        ruff_issues=10,
        bandit_issues=1,
    )
    config = FitnessConfig(0.5, 0.3, 0.2)

    # complexity: 0, issues: 0, median_ms: 25.0
    f2 = compute_fitness(
        gates_passed=True,
        benchmark=BenchmarkResult(25.0, 25.0, 25.0, 25.0, {}),
        complexity=ComplexityResult(0, 0, 0, {}),
        quality=QualityResult(0, 0, 0, 0, "local", []),
        baseline=baseline,
        weights=config,
    )
    assert f2.speedup == 4.0
    assert f2.speed_score == 0.8
    assert f2.complexity_score == 1.0
    assert f2.sonar_score == 1.0
    assert f2.total == 0.9

    # Non-zero complexity/issues
    f3 = compute_fitness(
        gates_passed=True,
        benchmark=BenchmarkResult(50.0, 50.0, 50.0, 50.0, {}),
        complexity=ComplexityResult(20, 10, 20, {}),
        quality=QualityResult(1, 1, 1, 0, "local", []),
        baseline=baseline,
        weights=config,
    )
    assert f3.complexity_score == 0.5
    assert f3.sonar_score == 1.0 / 2.5


def test_pareto_front_filtering_and_sorting():
    def _result(vid, alive, gates, ms, cx, ruff, total):
        return EvaluationResult(
            variant_id=vid,
            alive=alive,
            fitness=FitnessBreakdown(
                gates_passed=gates,
                total=total,
                speed_score=0,
                complexity_score=0,
                sonar_score=0,
                speedup=100 / ms,
            ),
            predator=PredatorVerdict(alive=alive, cause_of_death=None, flags=[]),
            benchmark=BenchmarkResult(ms, ms, ms, ms, {}),
            complexity=ComplexityResult(cx, cx, cx, {}),
            quality=QualityResult(ruff, 0, 0, 0, "local", []),
            tests=None,
        )

    results = [
        _result("dead", False, True, 10, 10, 0, 0.5),
        _result("fail", True, False, 10, 10, 0, 0.5),
        _result("speed", True, True, 10, 30, 2, 0.75),
        _result("quality", True, True, 20, 20, 0, 0.85),
        _result("balanced", True, True, 15, 15, 1, 0.80),
        _result("dominated", True, True, 30, 40, 5, 0.40),
    ]

    front = pareto_front(results)
    ids = [r.variant_id for r in front]
    assert ids == ["quality", "balanced", "speed"]
