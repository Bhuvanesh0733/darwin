# Phase 5B-1D: Implement Complete `src/darwin/orchestrator/supervisor.py` Matching `tests/test_supervisor.py`

## Rules
- NEVER run ANY git command (`git checkout`, `git commit`, `git push`, `git status`, etc.).
- Do NOT edit `tests/test_supervisor.py` unless a test helper needs fixing after reading `supervisor.py` and verifying all 4 gates.
- NEVER use `import subprocess`, `import random`, `# NOSONAR`, `# noqa`, `# nosec`, bare `except Exception`, or `@pytest.mark.asyncio`.
- Keep EVERY function `complexipy <= 10` (decompose into crisp small helpers), zero duplicated logic, zero unused imports.

## First Step
Read via `read_slice`:
1. `tests/test_supervisor.py` (every test defines exact contracts and signatures!)
2. `src/darwin/breeder/models.py` (exact `BreedSpec`, `BreedResult`, `StrategyStats` fields!)
3. `src/darwin/breeder/breeder.py` (lines 250–333 for `plan_generation_specs`, `run_single_child_async`, `update_strategy_stats`, `GenerationOutcome`)
4. `src/darwin/breeder/worktree.py` (exact `remove_worktree_async` signature!)

## Rewrite `src/darwin/orchestrator/supervisor.py`
Implement ALL required public functions cleanly with `complexipy <= 10` each:
1. `escalation_hints(plateau_count: int) -> list[str]` (`0`, `1`, `2`, `>=3`)
2. `init_run_state(run_id, generation, target_rel_path, base_branch, baseline, specs, parent_branches, strategy_stats, best_fitness=0.5, plateau_count=0, resumed_count=0) -> RunState` (handles both dict and `BreedSpec` via `_spec_attr`).
3. `reconcile_interrupted_run(run_dir: Path, repo_root: Path, worktrees_root: Path, allowed_runs_root: Path | None = None) -> RunState`:
   - Uses `resolve_safe_path(run_dir, allowed_runs_root)` when `allowed_runs_root` is provided.
   - Calls `remove_worktree_async` per pending child matching its EXACT parameter signature, catching ONLY `(OSError, RuntimeError)`.
   - Appends `"process stopped"` and `f"picked up again from generation {state.generation}, child {k} of {n}"` via `append_event(run_dir / "events.jsonl", run_dir, ...)`.
   - Increments `resumed_count`, `save_state`, returns updated `RunState`.
4. Clean private helpers:
   - `_default_parent_evals(fitness: float = 0.5) -> list[EvaluationResult]` returning `[EvaluationResult(variant_id="ancestor", alive=True, predator=PredatorVerdict(True, "", []), tests=None, benchmark=None, complexity=None, quality=None, fitness=FitnessBreakdown(fitness, 0.0, 0.0, 0.0, 1.0, True))]`.
   - `_specs_for_run(...) -> list[BreedSpec]`: returns `specs` if provided; else reconstructs `BreedSpec` from `existing_state.children` if present; else calls `asyncio.run(plan_generation_specs(...))` (passing `extra_hints=tuple(escalation_hints(plateau_count))`).
   - `_run_pending_children(...)`: executes only `vid in next_pending_children(state)`, building `BreedResult` with ALL required dataclass fields (`spec`, `success`, `session_id=""`, `duration_s=0.0`, `input_tokens=0`, `output_tokens=0`, `cost_usd=0.0`, `changed_files=[]`, `error=...`), persisting `advance_child_stage(..., stage="JUDGED", ...)` + `save_state` + `append_event("child judged", ...)` atomically per child.
   - `_finalize_generation(...) -> tuple[RunState, GenerationOutcome]`: collects evaluations (including previously judged children on resume), picks survivors + champion using `pareto_front` from `darwin.arena.fitness`, updates `strategy_stats` via `update_strategy_stats` from `darwin.breeder.breeder`, updates `best_fitness` & `plateau_count`, updates `state` (`stage="JUDGED"`), saves state, appends `"generation completed"`, returns `(state, outcome)`.
5. `run_supervised_generation(...) -> tuple[RunState, GenerationOutcome]` (matching every keyword parameter used in `tests/test_supervisor.py`!).
6. `run_evolution_loop(...) -> RunState` (matching every keyword parameter used in `tests/test_supervisor.py`!):
   - Validates `run_dir` via `resolve_safe_path(run_dir, allowed_runs_root)` when provided; `run_dir.mkdir(parents=True, exist_ok=True)`.
   - Handles: existing `COMPLETED` early return, existing incomplete state via `reconcile_interrupted_run` (resuming pending gen or advancing to `gen + 1`), fresh init, `KeepAwakeGuard()`, `time_budget_hours` check (`(time.monotonic() - start_t) >= time_budget_hours * 3600`), `_default_parent_evals(best_fitness)` fallback so `parent_evals` is never empty, updating `parent_branches` from `outcome.survivors`, marking final `stage="COMPLETED"`, saving state, appending `"evolution completed"`.

## Verify ALL 4 Gates Exit 0
Run:
`ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin.orchestrator.supervisor --cov-branch --cov-report=term-missing --cov-fail-under=90 tests/test_supervisor.py tests/test_breeder_loop.py`
