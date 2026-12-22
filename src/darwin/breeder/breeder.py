import asyncio
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from darwin.arena.evaluator import EvaluationResult, evaluate_variant
from darwin.arena.fitness import pareto_front
from darwin.arena.models import FitnessBreakdown, PredatorVerdict
from darwin.breeder.chooser import SeededChooser
from darwin.breeder.models import BreedResult, BreedSpec, StrategyStats
from darwin.breeder.selection import select_parents
from darwin.breeder.strategies import (
    build_crossover_prompt,
    build_mutation_prompt,
    pick_strategy,
)
from darwin.breeder.tirion_runner import TirionConfig, run_tirion_mutation_async
from darwin.breeder.worktree import (
    commit_worktree_changes_async,
    ensure_worktree_async,
    list_changed_files_async,
    read_branch_file_async,
    remove_worktree_async,
)
from darwin.config import DarwinConfig


@dataclass(frozen=True)
class GenerationOutcome:
    generation: int
    breed_results: list[BreedResult]
    evaluations: list[EvaluationResult]
    survivors: list[EvaluationResult]
    pareto: list[EvaluationResult]
    champion: EvaluationResult | None
    strategy_stats: dict[str, StrategyStats]


def format_parent_summary(res: EvaluationResult | None, baseline: Any) -> str:
    if res is None or res.benchmark is None or res.complexity is None or res.quality is None:
        return f"Baseline: {baseline.median_ms}ms, {baseline.total_complexity} complexity, {baseline.max_function_complexity} max complex, {baseline.ruff_issues} ruff, {baseline.bandit_issues} bandit"

    speedup = res.fitness.speedup
    return (
        f"Parent {res.variant_id}: Speedup {speedup:.2f}x, {res.benchmark.median_ms}ms, "
        f"{res.complexity.total_complexity} complexity, {res.quality.ruff_issues} ruff, "
        f"{res.quality.bandit_issues} bandit, fitness={res.fitness.total:.2f}"
    )


def update_strategy_stats(
    stats: dict[str, StrategyStats], strategy: str, survived: bool, fitness_total: float
) -> dict[str, StrategyStats]:
    s = stats.get(strategy, StrategyStats())
    new_stats = dict(stats)
    new_stats[strategy] = StrategyStats(
        attempts=s.attempts + 1,
        survivors=s.survivors + (1 if survived else 0),
        total_reward=s.total_reward + fitness_total,
    )
    return new_stats


def _failed_eval(variant_id: str, reason: str) -> EvaluationResult:
    return EvaluationResult(
        variant_id=variant_id,
        alive=False,
        predator=PredatorVerdict(False, reason, []),
        tests=None,
        benchmark=None,
        complexity=None,
        quality=None,
        fitness=FitnessBreakdown(0.0, 0.0, 0.0, 0.0, 0.0, False),
    )


async def _run_single_child(
    spec: BreedSpec,
    prompt_text: str,
    repo_root: Path,
    target_rel_path: str,
    corpus_path: Path,
    baseline: Any,
    config: DarwinConfig,
    tirion_cfg: TirionConfig,
    artifacts_root: Path,
    fuzz_seed: int,
    bench_runs: int,
    allow_holdout: bool,
    expected_hashes: dict[str, str] | None,
    semaphore: asyncio.Semaphore,
    worktrees_root: Path,
) -> tuple[BreedResult, EvaluationResult, str]:
    keep_branch = False
    async with semaphore:
        try:
            await ensure_worktree_async(
                repo_root, spec.worktree_path, spec.branch_name, spec.parent_branch, worktrees_root
            )
            breed_res = await run_tirion_mutation_async(
                spec, prompt_text, artifacts_root, tirion_cfg
            )
            if not breed_res.success:
                return (
                    breed_res,
                    _failed_eval(spec.variant_id, breed_res.error or "Breed failed"),
                    spec.branch_name,
                )

            changed = await list_changed_files_async(
                spec.worktree_path, spec.parent_branch, spec.worktree_path
            )
            breed_res = replace(breed_res, changed_files=changed)

            eval_res = await asyncio.to_thread(
                evaluate_variant,
                spec.variant_id,
                spec.worktree_path,
                repo_root,
                target_rel_path,
                corpus_path,
                baseline,
                config,
                changed,
                expected_hashes,
                fuzz_seed,
                bench_runs,
                allow_holdout,
            )

            if eval_res.alive and eval_res.fitness.gates_passed:
                await commit_worktree_changes_async(
                    spec.worktree_path,
                    spec.worktree_path,
                    changed or [target_rel_path],
                    f"evo: {spec.variant_id} ({spec.strategy})",
                )
                keep_branch = True
            else:
                keep_branch = False

            return (breed_res, eval_res, spec.branch_name)
        finally:
            await remove_worktree_async(
                repo_root,
                spec.worktree_path,
                worktrees_root,
                spec.branch_name,
                keep_branch=keep_branch,
            )


async def _build_child_spec_and_prompt(
    generation: int,
    child_index: int,
    run_id: str,
    worktrees_root: Path,
    repo_root: Path,
    parent_branches: dict[str, str],
    base_seed_branch: str,
    pa: EvaluationResult,
    pb: EvaluationResult | None,
    strategy: str,
    target_rel_path: str,
    baseline: Any,
    hints: list[str] | None = None,
) -> tuple[BreedSpec, str]:
    variant_id = f"g{generation:02d}-c{child_index:02d}"
    branch_name = f"evo/{run_id}/{variant_id}"
    worktree_path = worktrees_root / run_id / variant_id
    parent_branch = parent_branches.get(pa.variant_id, base_seed_branch)
    baseline_summary = format_parent_summary(None, baseline)

    if pb:
        parent_b_code = await read_branch_file_async(
            repo_root, parent_branches.get(pb.variant_id, base_seed_branch), target_rel_path
        )
        spec = BreedSpec(
            variant_id=variant_id,
            generation=generation,
            child_index=child_index,
            strategy=strategy,
            parent_ids=(pa.variant_id, pb.variant_id),
            parent_branch=parent_branch,
            branch_name=branch_name,
            worktree_path=worktree_path,
            is_crossover=True,
            parent_b_id=pb.variant_id,
            parent_b_code=parent_b_code,
        )
        prompt = build_crossover_prompt(
            spec,
            target_rel_path,
            format_parent_summary(pa, baseline),
            format_parent_summary(pb, baseline),
            baseline_summary,
            hints=hints,
        )
    else:
        spec = BreedSpec(
            variant_id=variant_id,
            generation=generation,
            child_index=child_index,
            strategy=strategy,
            parent_ids=(pa.variant_id,),
            parent_branch=parent_branch,
            branch_name=branch_name,
            worktree_path=worktree_path,
        )
        prompt = build_mutation_prompt(
            spec,
            target_rel_path,
            format_parent_summary(pa, baseline),
            baseline_summary,
            hints=hints,
        )

    return spec, prompt


async def run_generation_async(
    generation: int,
    run_id: str,
    parent_pool: list[EvaluationResult],
    parent_branches: dict[str, str],
    strategy_stats: dict[str, StrategyStats],
    repo_root: Path,
    worktrees_root: Path,
    artifacts_root: Path,
    corpus_path: Path,
    baseline: Any,
    config: DarwinConfig,
    tirion_cfg: TirionConfig,
    fuzz_seed: int = 1337,
    bench_runs: int = 5,
    allow_holdout: bool = True,
    expected_hashes: dict[str, str] | None = None,
    base_seed_branch: str = "ancestor",
    hints: list[str] | None = None,
    target_rel_path: str | None = None,
) -> GenerationOutcome:
    target_rel_path = target_rel_path or config.target.paths[0]
    chooser = SeededChooser(fuzz_seed + generation)
    parents = select_parents(
        parent_pool,
        config.evolution.population,
        config.evolution.crossover_count,
        config.evolution.tournament_k,
        seed=fuzz_seed + generation,
    )

    tasks = []
    semaphore = asyncio.Semaphore(max(1, config.evolution.concurrency))

    current_stats = dict(strategy_stats)

    for i, (pa, pb) in enumerate(parents):
        strategy = pick_strategy(current_stats, chooser).name
        spec, prompt = await _build_child_spec_and_prompt(
            generation,
            i,
            run_id,
            worktrees_root,
            repo_root,
            parent_branches,
            base_seed_branch,
            pa,
            pb,
            strategy,
            target_rel_path,
            baseline,
            hints=hints,
        )
        tasks.append(
            _run_single_child(
                spec,
                prompt,
                repo_root,
                target_rel_path,
                corpus_path,
                baseline,
                config,
                tirion_cfg,
                artifacts_root,
                fuzz_seed + generation,
                bench_runs,
                allow_holdout,
                expected_hashes,
                semaphore,
                worktrees_root,
            )
        )

    results = await asyncio.gather(*tasks)

    breed_results = [r[0] for r in results]
    evaluations = [r[1] for r in results]
    survivors = [e for e in evaluations if e.alive and e.fitness.gates_passed]
    survivors.sort(key=lambda e: e.fitness.total, reverse=True)
    survivors = survivors[: config.evolution.survivors]

    for res, eval_res, branch in results:
        if eval_res.alive and eval_res.fitness.gates_passed:
            parent_branches[eval_res.variant_id] = branch
            current_stats = update_strategy_stats(
                current_stats, res.spec.strategy, True, eval_res.fitness.total
            )
        else:
            current_stats = update_strategy_stats(current_stats, res.spec.strategy, False, 0.0)

    return GenerationOutcome(
        generation=generation,
        breed_results=breed_results,
        evaluations=evaluations,
        survivors=survivors,
        pareto=pareto_front(survivors),
        champion=survivors[0] if survivors else None,
        strategy_stats=current_stats,
    )


def run_generation(
    generation: int,
    run_id: str,
    parent_pool: list[EvaluationResult],
    parent_branches: dict[str, str],
    strategy_stats: dict[str, StrategyStats],
    repo_root: Path,
    worktrees_root: Path,
    artifacts_root: Path,
    corpus_path: Path,
    baseline: Any,
    config: DarwinConfig,
    tirion_cfg: TirionConfig,
    fuzz_seed: int = 1337,
    bench_runs: int = 5,
    allow_holdout: bool = True,
    expected_hashes: dict[str, str] | None = None,
    base_seed_branch: str = "ancestor",
    hints: list[str] | None = None,
    target_rel_path: str | None = None,
) -> GenerationOutcome:
    return asyncio.run(
        run_generation_async(
            generation,
            run_id,
            parent_pool,
            parent_branches,
            strategy_stats,
            repo_root,
            worktrees_root,
            artifacts_root,
            corpus_path,
            baseline,
            config,
            tirion_cfg,
            fuzz_seed,
            bench_runs,
            allow_holdout,
            expected_hashes,
            base_seed_branch,
            hints,
            target_rel_path,
        )
    )


async def plan_generation_specs(
    generation: int,
    config: DarwinConfig,
    parent_branches: dict[str, str],
    parent_evals: list[EvaluationResult],
    strategy_stats: dict[str, StrategyStats],
    repo_root: Path,
    worktrees_root: Path,
    run_id: str,
    extra_hints: tuple[str, ...] = (),
    seed: int = 1337,
    baseline: Any = None,
    base_seed_branch: str = "ancestor",
) -> list[BreedSpec]:
    chooser = SeededChooser(seed + generation)
    parents = select_parents(
        parent_evals,
        config.evolution.population,
        config.evolution.crossover_count,
        config.evolution.tournament_k,
        seed=seed + generation,
    )
    target_rel_path = config.target.paths[0]
    specs = []
    current_stats = dict(strategy_stats)
    for i, (pa, pb) in enumerate(parents):
        strategy = pick_strategy(current_stats, chooser).name
        spec, _ = await _build_child_spec_and_prompt(
            generation,
            i,
            run_id,
            worktrees_root,
            repo_root,
            parent_branches,
            base_seed_branch,
            pa,
            pb,
            strategy,
            target_rel_path,
            baseline,
            hints=list(extra_hints),
        )
        specs.append(spec)
    return specs


async def run_single_child_async(
    spec: BreedSpec,
    base_branch: str,
    target_rel_path: str,
    baseline: Any,
    config: DarwinConfig,
    tirion_cfg: TirionConfig,
    repo_root: Path,
    artifacts_root: Path,
    corpus_path: Path,
    fuzz_seed: int = 1337,
    bench_runs: int = 5,
    allow_holdout: bool = True,
    expected_hashes: dict[str, str] | None = None,
    worktrees_root: Path | None = None,
    hints: list[str] | tuple[str, ...] = (),
) -> tuple[BreedSpec, EvaluationResult]:
    worktrees_root = worktrees_root or repo_root / "worktrees"
    baseline_summary = format_parent_summary(None, baseline)
    parent_summary = format_parent_summary(None, baseline)
    if spec.is_crossover:
        prompt = build_crossover_prompt(
            spec,
            target_rel_path,
            parent_summary,
            parent_summary,
            baseline_summary,
            hints=list(hints),
        )
    else:
        prompt = build_mutation_prompt(
            spec, target_rel_path, parent_summary, baseline_summary, hints=list(hints)
        )

    semaphore = asyncio.Semaphore(1)
    _, eval_res, _ = await _run_single_child(
        spec,
        prompt,
        repo_root,
        target_rel_path,
        corpus_path,
        baseline,
        config,
        tirion_cfg,
        artifacts_root,
        fuzz_seed,
        bench_runs,
        allow_holdout,
        expected_hashes,
        semaphore,
        worktrees_root,
    )
    return spec, eval_res
