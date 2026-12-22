import json
from pathlib import Path

from darwin.arena.models import (
    BaselineMetrics,
    BenchmarkResult,
    ComplexityResult,
    EvaluationResult,
    FitnessBreakdown,
    QualityResult,
)
from darwin.arena.sandbox import resolve_safe_path


def load_baseline(path: Path, allowed_root: Path) -> BaselineMetrics:
    safe_path = resolve_safe_path(path, allowed_root)
    with open(safe_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return BaselineMetrics(
        median_ms=data["median_ms"],
        total_complexity=data["total_complexity"],
        max_function_complexity=data["max_function_complexity"],
        ruff_issues=data["ruff_issues"],
        bandit_issues=data["bandit_issues"],
        throughput_mb_s=float(data.get("throughput_mb_s", 0.0)),
    )


def compute_fitness(
    gates_passed: bool,
    benchmark: BenchmarkResult | None,
    complexity: ComplexityResult | None,
    quality: QualityResult | None,
    baseline: BaselineMetrics,
    weights: object,  # Using object to avoid circular import issues with DarwinConfig
) -> FitnessBreakdown:
    if (
        not gates_passed
        or not benchmark
        or not complexity
        or not quality
        or benchmark.median_ms <= 0
    ):
        return FitnessBreakdown(0.0, 0.0, 0.0, 0.0, 0.0, False)

    speedup = baseline.median_ms / benchmark.median_ms
    speed_score = baseline.median_ms / (baseline.median_ms + benchmark.median_ms)

    eff_cx = 0.6 * complexity.total_complexity + 0.4 * complexity.max_function_complexity
    base_cx = max(1.0, 0.6 * baseline.total_complexity + 0.4 * baseline.max_function_complexity)
    complexity_score = 1.0 if eff_cx <= 0 else base_cx / (base_cx + eff_cx)

    weighted_issues = quality.ruff_issues + 3 * quality.bandit_issues + 2 * quality.sonar_issues
    sonar_score = 1.0 / (1.0 + 0.25 * max(0, weighted_issues))

    total = round(
        weights.speed_weight * speed_score
        + weights.complexity_weight * complexity_score
        + weights.sonar_weight * sonar_score,
        6,
    )

    return FitnessBreakdown(total, speed_score, complexity_score, sonar_score, speedup, True)


def _weighted_issues(quality: QualityResult) -> int:
    return quality.ruff_issues + 3 * quality.bandit_issues + 2 * quality.sonar_issues


def _dominates(a: EvaluationResult, b: EvaluationResult) -> bool:
    if not (
        a.alive
        and a.fitness.gates_passed
        and a.benchmark
        and a.complexity
        and a.quality
        and b.alive
        and b.fitness.gates_passed
        and b.benchmark
        and b.complexity
        and b.quality
    ):
        return False

    a_vals = (a.benchmark.median_ms, a.complexity.total_complexity, _weighted_issues(a.quality))
    b_vals = (b.benchmark.median_ms, b.complexity.total_complexity, _weighted_issues(b.quality))

    return all(a_v <= b_v for a_v, b_v in zip(a_vals, b_vals)) and any(
        a_v < b_v for a_v, b_v in zip(a_vals, b_vals)
    )


def pareto_front(results: list[EvaluationResult]) -> list[EvaluationResult]:
    survivors = [
        r
        for r in results
        if r.alive and r.fitness.gates_passed and r.benchmark and r.complexity and r.quality
    ]

    pareto = []
    for i, candidate in enumerate(survivors):
        is_dominated = False
        for j, other in enumerate(survivors):
            if i != j and _dominates(other, candidate):
                is_dominated = True
                break
        if not is_dominated:
            pareto.append(candidate)

    pareto.sort(key=lambda r: r.fitness.total, reverse=True)
    return pareto
