import asyncio
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from darwin.arena.fitness import pareto_front
from darwin.arena.models import EvaluationResult, FitnessBreakdown, PredatorVerdict
from darwin.arena.sandbox import resolve_safe_path
from darwin.breeder.breeder import (
    GenerationOutcome,
    plan_generation_specs,
    run_single_child_async,
    update_strategy_stats,
)
from darwin.breeder.models import BreedSpec
from darwin.breeder.worktree import remove_worktree_async
from darwin.orchestrator.keep_awake import KeepAwakeGuard
from darwin.orchestrator.ledger import append_event
from darwin.orchestrator.models import ChildProgress, RunState
from darwin.orchestrator.state import (
    advance_child_stage,
    load_state,
    next_pending_children,
    save_state,
)


def escalation_hints(plateau_count: int) -> list[str]:
    if plateau_count <= 0:
        return []
    if plateau_count == 1:
        return ["cursor slicing", "precompiled regex"]
    if plateau_count == 2:
        return ["jump dispatch table", "complexipy <= 8"]
    return ["C-speed str.find string scanning", "chunk escape table", "zero extra allocations"]


def _spec_attr(spec: Any, key: str) -> Any:
    return spec[key] if isinstance(spec, dict) else getattr(spec, key)


def _reconstruct_pending_specs(
    existing_state: RunState, worktrees_root: Path, base_branch: str
) -> list[BreedSpec]:
    parent_branch = next(
        (b for k, b in existing_state.parent_branches.items() if k != base_branch), base_branch
    )
    specs = []
    for i, (vid, child) in enumerate(existing_state.children.items()):
        if child.stage != "JUDGED":
            specs.append(
                BreedSpec(
                    variant_id=vid,
                    generation=existing_state.generation,
                    child_index=i,
                    strategy=child.strategy,
                    parent_ids=(parent_branch,),
                    parent_branch=parent_branch,
                    branch_name=child.branch_name,
                    worktree_path=worktrees_root / existing_state.run_id / vid,
                )
            )
    return specs


def init_run_state(
    run_id: str,
    generation: int,
    target_rel_path: str,
    base_branch: str,
    baseline: Any,
    specs: list[Any],
    parent_branches: dict[str, str],
    strategy_stats: dict[str, Any],
    best_fitness: float = 0.5,
    plateau_count: int = 0,
    resumed_count: int = 0,
    champion_id: str | None = None,
) -> RunState:
    children = {
        _spec_attr(spec, "variant_id"): ChildProgress(
            variant_id=_spec_attr(spec, "variant_id"),
            stage="PLANNED",
            branch_name=_spec_attr(spec, "branch_name"),
            strategy=_spec_attr(spec, "strategy"),
        )
        for spec in specs
    }

    return RunState(
        run_id=run_id,
        generation=generation,
        stage="PLANNED",
        target_rel_path=target_rel_path,
        base_branch=base_branch,
        children=children,
        parent_branches=parent_branches,
        survivor_ids=[],
        champion_id=champion_id,
        best_fitness=best_fitness,
        plateau_count=plateau_count,
        strategy_stats=strategy_stats,
        started_utc=datetime.now(UTC).isoformat(),
        updated_utc=datetime.now(UTC).isoformat(),
        resumed_count=resumed_count,
    )


def reconcile_interrupted_run(
    run_dir: Path, repo_root: Path, worktrees_root: Path, allowed_runs_root: Path | None = None
) -> RunState:
    if allowed_runs_root:
        run_dir = resolve_safe_path(run_dir, allowed_runs_root)
    state = load_state(run_dir / "state.json", run_dir)
    pending = next_pending_children(state)
    n = len(state.children)
    k = (n - len(pending) + 1) if pending else n

    for vid in pending:
        wt_path = worktrees_root / state.run_id / vid
        try:
            asyncio.run(
                remove_worktree_async(repo_root, wt_path, worktrees_root, keep_branch=False)
            )
        except OSError, RuntimeError:
            pass

    append_event(
        run_dir / "events.jsonl",
        run_dir,
        "process stopped",
        {"generation": state.generation, "pending": len(pending)},
    )
    append_event(
        run_dir / "events.jsonl",
        run_dir,
        f"picked up again from generation {state.generation}, child {k} of {n}",
        {"generation": state.generation, "child": k, "total": n},
    )

    new_state = replace(state, resumed_count=state.resumed_count + 1)
    save_state(new_state, run_dir / "state.json", run_dir)
    return new_state


def _default_parent_evals(fitness: float = 0.5) -> list[EvaluationResult]:
    return [
        EvaluationResult(
            variant_id="ancestor",
            alive=True,
            predator=PredatorVerdict(True, "", []),
            tests=None,
            benchmark=None,
            complexity=None,
            quality=None,
            fitness=FitnessBreakdown(fitness, 0.0, 0.0, 0.0, 1.0, True),
        )
    ]


def _specs_for_run(
    generation: int,
    config: Any,
    parent_branches: dict[str, str],
    parent_evals: list[EvaluationResult],
    strategy_stats: dict[str, Any],
    repo_root: Path,
    worktrees_root: Path,
    run_id: str,
    baseline: Any,
    specs: list[Any] | None,
    base_seed_branch: str,
    plateau_count: int,
) -> list[Any]:
    if specs:
        return list(specs)
    hints = tuple(escalation_hints(plateau_count))
    return asyncio.run(
        plan_generation_specs(
            generation=generation,
            config=config,
            parent_branches=parent_branches,
            parent_evals=parent_evals,
            strategy_stats=strategy_stats,
            repo_root=repo_root,
            worktrees_root=worktrees_root,
            run_id=run_id,
            extra_hints=hints,
            baseline=baseline,
            base_seed_branch=base_seed_branch,
        )
    )


def _run_single_child_eval(
    spec: Any,
    state: RunState,
    repo_root: Path,
    worktrees_root: Path,
    config: Any,
    tirion_cfg: Any,
    artifacts_root: Path,
    corpus_path: Path,
    child_executor: Any,
    baseline: Any = None,
    bench_runs: int = 3,
) -> EvaluationResult:
    hints = escalation_hints(state.plateau_count)
    if child_executor is not None:
        return child_executor(spec, hints)
    _, eval_res = asyncio.run(
        run_single_child_async(
            spec=spec,
            base_branch=state.base_branch,
            target_rel_path=state.target_rel_path,
            baseline=baseline,
            config=config,
            tirion_cfg=tirion_cfg,
            repo_root=repo_root,
            artifacts_root=artifacts_root,
            corpus_path=corpus_path,
            worktrees_root=worktrees_root,
            hints=hints,
            bench_runs=bench_runs,
        )
    )
    return eval_res


def _build_child_judged_payload(
    state: RunState,
    spec: Any,
    vid: str,
    branch_name: str,
    strategy: str,
    eval_res: EvaluationResult,
) -> dict[str, object]:
    return {
        "generation": state.generation,
        "variant_id": vid,
        "parent_ids": list(_spec_attr(spec, "parent_ids"))
        if hasattr(spec, "parent_ids") or (isinstance(spec, dict) and "parent_ids" in spec)
        else [state.base_branch],
        "strategy": strategy,
        "branch_name": branch_name,
        "alive": eval_res.alive,
        "killed_reason": (
            eval_res.predator.cause_of_death
            if eval_res.predator and eval_res.predator.cause_of_death
            else (
                f"tests failed (public={eval_res.tests.public_passed}, fuzz={eval_res.tests.fuzz_passed}, holdout={eval_res.tests.holdout_passed})"
                if eval_res.tests
                else "failed"
            )
        )
        if not eval_res.alive
        else "",
        "cheating_flags": [f"{f.detector}: {f.message}" for f in eval_res.predator.flags]
        if eval_res.predator
        else [],
        "fitness": round(eval_res.fitness.total, 6),
        "median_ms": round(eval_res.benchmark.median_ms, 2) if eval_res.benchmark else 0.0,
        "throughput_mb_s": round(eval_res.benchmark.throughput_mb_s, 4)
        if eval_res.benchmark
        else 0.0,
        "speedup": round(eval_res.fitness.speedup, 4),
        "complexity": eval_res.complexity.total_complexity if eval_res.complexity else 0,
        "max_complexity": eval_res.complexity.max_function_complexity if eval_res.complexity else 0,
    }


def _run_pending_children(
    state: RunState,
    specs: list[Any],
    run_dir: Path,
    repo_root: Path,
    worktrees_root: Path,
    config: Any,
    tirion_cfg: Any,
    artifacts_root: Path,
    corpus_path: Path,
    child_executor: Any,
    baseline: Any = None,
) -> RunState:
    pending = next_pending_children(state)
    for vid in pending:
        spec = next((s for s in specs if _spec_attr(s, "variant_id") == vid), None)
        if not spec:
            continue
        eval_res = _run_single_child_eval(
            spec,
            state,
            repo_root,
            worktrees_root,
            config,
            tirion_cfg,
            artifacts_root,
            corpus_path,
            child_executor,
            baseline=baseline,
            bench_runs=3,
        )
        print(
            f"[darwin] gen={state.generation} child={vid} strategy={_spec_attr(spec, 'strategy')} alive={eval_res.alive} speedup={eval_res.fitness.speedup:.2f}x fit={eval_res.fitness.total:.4f}",
            flush=True,
        )
        branch_name = _spec_attr(spec, "branch_name")
        strategy = _spec_attr(spec, "strategy")
        progress = ChildProgress(
            variant_id=vid,
            stage="JUDGED",
            branch_name=branch_name,
            strategy=strategy,
            alive=eval_res.alive,
            fitness=eval_res.fitness.total,
            speedup=eval_res.fitness.speedup,
            complexity=eval_res.complexity.total_complexity if eval_res.complexity else 0,
        )
        state = advance_child_stage(state, progress)
        save_state(state, run_dir / "state.json", run_dir)
        payload = _build_child_judged_payload(state, spec, vid, branch_name, strategy, eval_res)
        append_event(run_dir / "events.jsonl", run_dir, "child judged", payload)
    return state


def _finalize_generation(
    state: RunState,
    specs: list[Any],
    run_dir: Path,
    strategy_stats: dict[str, Any],
    best_fitness: float,
    plateau_count: int,
) -> tuple[RunState, GenerationOutcome]:
    evaluations = []
    for vid, child in state.children.items():
        evaluations.append(
            EvaluationResult(
                variant_id=vid,
                alive=child.alive,
                predator=PredatorVerdict(child.alive, "", []),
                tests=None,
                benchmark=None,
                complexity=None,
                quality=None,
                fitness=FitnessBreakdown(child.fitness, 0.0, 0.0, 0.0, child.speedup, True),
            )
        )
    survivors = [e for e in evaluations if e.alive]
    survivors.sort(key=lambda e: e.fitness.total, reverse=True)
    pareto = pareto_front(survivors)
    champion = survivors[0] if survivors else None

    current_stats = dict(strategy_stats)
    for spec in specs:
        vid = _spec_attr(spec, "variant_id")
        strategy = _spec_attr(spec, "strategy")
        child = state.children.get(vid)
        if child and child.alive:
            current_stats = update_strategy_stats(current_stats, strategy, True, child.fitness)
        else:
            current_stats = update_strategy_stats(current_stats, strategy, False, 0.0)

    champ_fitness = champion.fitness.total if champion else best_fitness
    new_best = max(best_fitness, champ_fitness)
    new_plateau = 0 if (champion and champ_fitness > best_fitness) else plateau_count + 1

    state = replace(
        state,
        stage="JUDGED",
        survivor_ids=[e.variant_id for e in survivors],
        champion_id=champion.variant_id
        if (champion and champ_fitness > best_fitness)
        else state.champion_id,
        best_fitness=new_best,
        plateau_count=new_plateau,
        strategy_stats=current_stats,
    )
    save_state(state, run_dir / "state.json", run_dir)
    append_event(
        run_dir / "events.jsonl",
        run_dir,
        "generation completed",
        {
            "generation": state.generation,
            "champion_id": state.champion_id,
            "best_fitness": round(state.best_fitness, 6),
            "best_speedup": round(champion.fitness.speedup, 4) if champion else 1.0,
            "survivor_count": len(survivors),
            "killed_count": len(evaluations) - len(survivors),
        },
    )

    outcome = GenerationOutcome(
        generation=state.generation,
        breed_results=[],
        evaluations=evaluations,
        survivors=survivors,
        pareto=pareto,
        champion=champion,
        strategy_stats=current_stats,
    )
    return state, outcome


def _init_supervised_state(
    run_dir: Path,
    generation: int,
    base_branch: str,
    specs: list[Any] | None,
    parent_branches: dict[str, str],
    strategy_stats: dict[str, Any],
    baseline: Any,
    config: Any,
    best_fitness: float,
    plateau_count: int,
    existing_state: RunState | None,
    champion_id: str | None,
) -> tuple[RunState, list[Any]]:
    target_path = (
        config.target.paths[0] if config and hasattr(config, "target") else "target.py"
    )
    if existing_state and existing_state.generation == generation:
        return existing_state, (specs or [])

    run_specs = specs or []
    champ = (
        champion_id
        if champion_id is not None
        else (existing_state.champion_id if existing_state else None)
    )
    state = init_run_state(
        run_dir.name,
        generation,
        target_path,
        base_branch,
        baseline,
        run_specs,
        parent_branches,
        strategy_stats,
        best_fitness=best_fitness,
        plateau_count=plateau_count,
        champion_id=champ,
    )
    run_dir.mkdir(parents=True, exist_ok=True)
    save_state(state, run_dir / "state.json", run_dir)
    return state, run_specs


def run_supervised_generation(
    run_dir: Path,
    repo_root: Path,
    worktrees_root: Path,
    generation: int,
    base_branch: str = "ancestor",
    specs: list[Any] | None = None,
    parent_branches: dict[str, str] | None = None,
    strategy_stats: dict[str, Any] | None = None,
    baseline: Any = None,
    config: Any = None,
    tirion_cfg: Any = None,
    artifacts_root: Path | None = None,
    corpus_path: Path | None = None,
    child_executor: Any = None,
    best_fitness: float = 0.5,
    plateau_count: int = 0,
    existing_state: RunState | None = None,
    allowed_runs_root: Path | None = None,
    champion_id: str | None = None,
) -> tuple[RunState, GenerationOutcome]:
    parent_branches = parent_branches or {}
    strategy_stats = strategy_stats or {}
    artifacts_root = artifacts_root or repo_root / "artifacts"
    corpus_path = corpus_path or repo_root / "corpus"

    state, run_specs = _init_supervised_state(
        run_dir,
        generation,
        base_branch,
        specs,
        parent_branches,
        strategy_stats,
        baseline,
        config,
        best_fitness,
        plateau_count,
        existing_state,
        champion_id,
    )

    state = _run_pending_children(
        state,
        run_specs,
        run_dir,
        repo_root,
        worktrees_root,
        config,
        tirion_cfg,
        artifacts_root,
        corpus_path,
        child_executor,
        baseline=baseline,
    )
    return _finalize_generation(
        state, run_specs, run_dir, state.strategy_stats, state.best_fitness, state.plateau_count
    )


def _init_loop_state(
    run_dir: Path,
    repo_root: Path,
    worktrees_root: Path,
    allowed_runs_root: Path | None,
    base_branch: str,
) -> tuple[int, dict[str, str], dict[str, Any], float, int, RunState | None, str | None]:
    state_file = run_dir / "state.json"
    parent_branches = {base_branch: base_branch}
    strategy_stats: dict[str, Any] = {}
    best_fitness = 0.5
    plateau_count = 0
    start_gen = 1
    existing_state = None

    if state_file.exists():
        existing_state = load_state(state_file, run_dir)
        if existing_state.stage == "COMPLETED":
            return (
                start_gen,
                parent_branches,
                strategy_stats,
                best_fitness,
                plateau_count,
                existing_state,
                existing_state.champion_id,
            )
        existing_state = reconcile_interrupted_run(
            run_dir, repo_root, worktrees_root, allowed_runs_root
        )
        if not next_pending_children(existing_state):
            start_gen = existing_state.generation + 1
            existing_state = None
        else:
            start_gen = existing_state.generation
        parent_branches = existing_state.parent_branches if existing_state else parent_branches
        strategy_stats = existing_state.strategy_stats if existing_state else strategy_stats
        best_fitness = existing_state.best_fitness if existing_state else best_fitness
        plateau_count = existing_state.plateau_count if existing_state else plateau_count

    champion_id = existing_state.champion_id if existing_state else None
    return (
        start_gen,
        parent_branches,
        strategy_stats,
        best_fitness,
        plateau_count,
        existing_state,
        champion_id,
    )


def _advance_parent_pool(
    outcome: Any, state: RunState, parent_branches: dict[str, str]
) -> tuple[list[Any], dict[str, str]]:
    parent_evals = _default_parent_evals(state.best_fitness)
    if outcome.survivors:
        parent_evals = outcome.survivors
        for s in outcome.survivors:
            if s.variant_id in state.children:
                parent_branches[s.variant_id] = state.children[s.variant_id].branch_name
    return parent_evals, parent_branches


def _cooldown_if_needed(
    gen: int,
    max_generations: int,
    gen_pause_s: float,
    start_t: float,
    time_budget_hours: float,
) -> None:
    if gen < max_generations and gen_pause_s > 0:
        elapsed = time.monotonic() - start_t
        remaining = time_budget_hours * 3600 - elapsed
        sleep_s = min(gen_pause_s, max(0.0, remaining))
        if sleep_s > 0:
            print(f"[darwin] cooling down {sleep_s:.0f}s before gen {gen + 1}", flush=True)
            time.sleep(sleep_s)


def run_evolution_loop(
    run_dir: Path,
    repo_root: Path,
    worktrees_root: Path,
    config: Any,
    max_generations: int,
    time_budget_hours: float,
    baseline: Any,
    artifacts_root: Path,
    corpus_path: Path,
    base_branch: str = "ancestor",
    tirion_cfg: Any = None,
    child_executor: Any = None,
    allowed_runs_root: Path | None = None,
    gen_pause_s: float = 0.0,
) -> RunState:
    if allowed_runs_root:
        run_dir = resolve_safe_path(run_dir, allowed_runs_root)
    run_dir.mkdir(parents=True, exist_ok=True)
    start_t = time.monotonic()

    (
        start_gen,
        parent_branches,
        strategy_stats,
        best_fitness,
        plateau_count,
        existing_state,
        champion_id,
    ) = _init_loop_state(run_dir, repo_root, worktrees_root, allowed_runs_root, base_branch)
    if existing_state and existing_state.stage == "COMPLETED":
        return existing_state

    parent_evals = _default_parent_evals(best_fitness)
    state = existing_state
    state_file = run_dir / "state.json"

    with KeepAwakeGuard():
        for gen in range(start_gen, max_generations + 1):
            if (time.monotonic() - start_t) >= time_budget_hours * 3600:
                break
            gen_existing = (
                existing_state if (existing_state and existing_state.generation == gen) else None
            )
            specs = (
                _specs_for_run(
                    gen,
                    config,
                    parent_branches,
                    parent_evals,
                    strategy_stats,
                    repo_root,
                    worktrees_root,
                    run_dir.name,
                    baseline,
                    None,
                    base_branch,
                    plateau_count,
                )
                if not gen_existing
                else _reconstruct_pending_specs(gen_existing, worktrees_root, base_branch)
            )

            state, outcome = run_supervised_generation(
                run_dir=run_dir,
                repo_root=repo_root,
                worktrees_root=worktrees_root,
                generation=gen,
                base_branch=base_branch,
                specs=specs,
                parent_branches=parent_branches,
                strategy_stats=strategy_stats,
                baseline=baseline,
                config=config,
                tirion_cfg=tirion_cfg,
                artifacts_root=artifacts_root,
                corpus_path=corpus_path,
                child_executor=child_executor,
                allowed_runs_root=allowed_runs_root,
                best_fitness=best_fitness,
                plateau_count=plateau_count,
                existing_state=gen_existing,
                champion_id=champion_id,
            )
            existing_state = None
            parent_evals, parent_branches = _advance_parent_pool(outcome, state, parent_branches)
            best_fitness = state.best_fitness
            plateau_count = state.plateau_count
            strategy_stats = state.strategy_stats
            champion_id = state.champion_id
            _cooldown_if_needed(gen, max_generations, gen_pause_s, start_t, time_budget_hours)

    final_state = replace(
        state
        if state
        else init_run_state(
            run_dir.name,
            1,
            config.target.paths[0],
            base_branch,
            baseline,
            [],
            parent_branches,
            strategy_stats,
        ),
        stage="COMPLETED",
    )
    save_state(final_state, state_file, run_dir)
    append_event(
        run_dir / "events.jsonl",
        run_dir,
        "evolution completed",
        {"generation": final_state.generation},
    )
    return final_state
