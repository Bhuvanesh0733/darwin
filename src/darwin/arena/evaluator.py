from pathlib import Path

from darwin.arena.bench import run_variant_benchmark
from darwin.arena.complexity import measure_complexity
from darwin.arena.fitness import compute_fitness
from darwin.arena.models import EvaluationResult, FitnessBreakdown
from darwin.arena.sandbox import resolve_safe_path
from darwin.arena.sonar import measure_local_quality
from darwin.arena.tests_runner import module_name_from_path, run_test_gates
from darwin.predator.judge import judge_variant


def evaluate_variant(
    variant_id: str,
    worktree_root: Path,
    repo_root: Path,
    target_rel_path: str,
    corpus_path: Path,
    baseline: object,
    config: object,
    changed_files: list[str] | None = None,
    expected_hashes: dict[str, str] | None = None,
    fuzz_seed: int = 1337,
    bench_runs: int = 5,
    allow_holdout: bool = True,
) -> EvaluationResult:

    source_code_path = resolve_safe_path(worktree_root / target_rel_path, worktree_root)
    with open(source_code_path, "r", encoding="utf-8") as f:
        source_code = f.read()

    module_name = module_name_from_path(target_rel_path)
    predator = judge_variant(
        source_code, changed_files or [], [target_rel_path], expected_hashes, worktree_root
    )

    if not predator.alive:
        return EvaluationResult(
            variant_id,
            False,
            predator,
            None,
            None,
            None,
            None,
            FitnessBreakdown(0.0, 0.0, 0.0, 0.0, 0.0, False),
        )

    tests = run_test_gates(
        worktree_root, repo_root, module_name, fuzz_seed, require_holdout=allow_holdout
    )
    if not tests.passed:
        return EvaluationResult(
            variant_id,
            False,
            predator,
            tests,
            None,
            None,
            None,
            FitnessBreakdown(0.0, 0.0, 0.0, 0.0, 0.0, False),
        )

    bench = run_variant_benchmark(
        worktree_root, repo_root, corpus_path, module_name, runs=bench_runs
    )
    cx = measure_complexity(source_code_path, worktree_root)
    quality = measure_local_quality(source_code_path, worktree_root)

    fitness = compute_fitness(tests.passed, bench, cx, quality, baseline, config.fitness)

    return EvaluationResult(variant_id, True, predator, tests, bench, cx, quality, fitness)
