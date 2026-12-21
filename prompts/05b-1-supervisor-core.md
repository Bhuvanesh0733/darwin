# Phase 5B-1: Complete `supervisor.py` & `tests/test_supervisor.py`

## First Step
Call `read_slice` ONLY on:
1. `src/darwin/breeder/breeder.py`
2. `src/darwin/breeder/worktree.py`
3. `src/darwin/orchestrator/supervisor.py`
4. `tests/test_supervisor.py`

## Rules
- NEVER run `git commit` or `git push`.
- NEVER use `import subprocess`, `import random`, `# NOSONAR`, `# noqa`, `# nosec`, bare `except Exception`, or `@pytest.mark.asyncio`.
- NEVER leave ANY `pass`, `# Placeholder`, `# TODO`, or `# Skipping` stub anywhere!
- Keep EVERY function `complexipy <= 10` (decompose into crisp small helpers), zero duplicated logic, shallow nesting.

## 1. Extract 2 Clean Public Helpers in `src/darwin/breeder/breeder.py`
Inspect `src/darwin/breeder/breeder.py` and expose without duplicating logic (preserve `run_generation` & `run_generation_async` 100% for `tests/test_breeder_loop.py`):
- `plan_generation_specs(generation, config, parent_branches, parent_evals, strategy_stats, repo_root, worktrees_root, run_id, extra_hints=(), seed=1337) -> list[BreedSpec]`
- `run_single_child_async(spec, base_branch, target_rel_path, baseline, config, tirion_cfg, repo_root, artifacts_root, corpus_path) -> tuple[BreedSpec, EvaluationResult]`

## 2. Finish `src/darwin/orchestrator/supervisor.py`
Fix the broken/incomplete sections cleanly:
- Import `remove_worktree_async` from `darwin.breeder.worktree`, `pareto_front` from `darwin.arena.fitness`, `GenerationOutcome`, `plan_generation_specs`, `run_single_child_async`, `update_strategy_stats` from `darwin.breeder.breeder`, and `ChildProgress`, `RunState` cleanly.
- Keep `escalation_hints` and `init_run_state` working cleanly (supporting both dict and `BreedSpec`).
- In `reconcile_interrupted_run`: verify exact `remove_worktree_async` parameter order from `worktree.py`!
- Add small helper `_specs_for_run(...)`: if `specs` is given use it; if `existing_state` has `children`, construct `BreedSpec` per child using `worktrees_root / state.run_id / vid` and prompt with `escalation_hints(plateau_count)`; else call `plan_generation_specs(...)`.
- Finish `run_supervised_generation(...) -> tuple[RunState, GenerationOutcome]`:
  - Accepts `base_branch: str = "ancestor"`, `specs: list[BreedSpec] | None = None`, `existing_state: RunState | None = None`, `child_executor=None`, `allowed_runs_root: Path | None = None`.
  - Pass `base_branch` (NOT hardcoded `"ancestor"`) into `init_run_state`.
  - Execute ONLY `vid in next_pending_children(state)` (skip already-`JUDGED` children!). Call `child_executor(spec, hints)` when provided else `asyncio.run(run_single_child_async(...))`.
  - Persist `advance_child_stage` + `save_state` + `append_event(..., "child judged", ...)` atomically right as each child completes.
  - Build real `GenerationOutcome(generation, specs, evaluations, survivors, champion, updated_stats, total_cost_usd)` using `pareto_front` & `update_strategy_stats` (never return `None`!).
  - Compute `new_best_fitness` & `new_plateau` (`0` if `champion` improved over `best_fitness` else `plateau_count + 1`), update `state = replace(state, stage="JUDGED", survivor_ids=..., champion_id=..., best_fitness=..., plateau_count=..., strategy_stats=updated_stats)`, `save_state`, `append_event(..., "generation completed", ...)`, return `(state, outcome)`.
- Finish `run_evolution_loop(...) -> RunState` (remove unreachable return/comment stubs completely!):
  - Inside `with KeepAwakeGuard():`:
    - Validate `run_dir` via `resolve_safe_path` if `allowed_runs_root` provided; ensure `run_dir.mkdir(parents=True, exist_ok=True)`.
    - If `state_file.exists()`: load state; if `state.stage == "COMPLETED"` return it immediately; else call `reconcile_interrupted_run(...)`, recover `start_gen` (`state.generation` if `next_pending_children(state)` else `state.generation + 1`), `existing_state = state if next_pending_children(state) else None`, `parent_branches = dict(state.parent_branches or {"ancestor": base_branch})`, `best_fitness = state.best_fitness`, `plateau_count = state.plateau_count`, `strategy_stats = dict(state.strategy_stats)`.
    - Else start at `start_gen = 1`, `existing_state = None`, `parent_branches = {"ancestor": base_branch}`, `best_fitness = 0.5`, `plateau_count = 0`, `strategy_stats = {}`.
    - Loop `for gen in range(start_gen, max_generations + 1)`: check `(time.monotonic() - start_t) >= time_budget_hours * 3600` -> `break`, run `run_supervised_generation(...)`, propagate surviving `parent_branches` (fallback to existing if no survivors), `parent_evals`, `best_fitness`, `plateau_count`, `strategy_stats`, clear `existing_state = None`.
    - Ensure `state` exists (even if 0 gens executed due to 0 budget -> `init_run_state` empty/PLANNED updated to COMPLETED), set `state = replace(state, stage="COMPLETED")`, `save_state`, `append_event(..., "evolution completed", {"generation": state.generation})`, return `state`.

## 3. Complete `tests/test_supervisor.py` (ZERO stubs!)
Write full synchronous tests covering:
- `escalation_hints(0, 1, 2, 5)`
- `init_run_state` with dict + `BreedSpec`
- `reconcile_interrupted_run` (1 judged + 2 planned -> assert ONLY `c01` & `c02` worktree removal called, events chain valid with `"process stopped"` and `"picked up again from generation 1, child 2 of 3"`, `resumed_count == 1`)
- `run_supervised_generation` fresh + resume skipping already-`JUDGED` `c00` (assert `child_executor` NOT called for `c00`) + returns real `GenerationOutcome`
- `run_evolution_loop` (2-gen run, interrupted resume mid-gen 1 -> gen 2, already-`COMPLETED` early return, zero budget `COMPLETED` return).

## 4. Verify ALL Gates Exit 0
Run:
1. `ruff check src tests`
2. `bandit -r src`
3. `complexipy src/darwin`
4. `python -m pytest -p no:asyncio --cov=darwin.orchestrator.supervisor --cov-branch --cov-report=term-missing --cov-fail-under=90 tests/test_supervisor.py tests/test_breeder_loop.py`
