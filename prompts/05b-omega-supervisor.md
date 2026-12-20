# Phase 5B: Implement Supervised Evolution Orchestrator & CLI Subcommands

Create `src/darwin/orchestrator/supervisor.py`, extend `src/darwin/cli.py` with `evolve` / `reconcile` / `verify-chain` subcommands, export from `src/darwin/orchestrator/__init__.py`, and test thoroughly in `tests/test_supervisor.py`.
Read `src/darwin/orchestrator/__init__.py`, `models.py`, `state.py`, `ledger.py`, `keep_awake.py`, `src/darwin/breeder/breeder.py`, and `src/darwin/cli.py` via `read_slice` first.
Do NOT run `git commit` or `git push`. NEVER use `import subprocess`, `import random`, `# NOSONAR`, `# noqa`, `# nosec`, or bare `except Exception`.
Keep functions small (`complexipy` <= 10), zero duplicated logic, shallow nesting, all paths verified via `resolve_safe_path`.

## 1. Implement `src/darwin/orchestrator/supervisor.py`
- `escalation_hints(plateau_count: int) -> list[str]`:
  - Returns progressive optimization hints when plateau >= 1 (e.g. `>= 1`: cursor slicing + precompiled regex; `>= 2`: jump dispatch table + `complexipy <= 8`; `>= 3`: C-speed `str.find` string scanning + chunk escape table + zero extra allocations).
- `init_run_state(run_id: str, generation: int, target_rel_path: str, base_branch: str, baseline: BaselineMetrics, specs: list[BreedSpec], parent_branches: dict[str, str], strategy_stats: dict[str, StrategyStats], best_fitness: float = 0.5, plateau_count: int = 0, resumed_count: int = 0) -> RunState`:
  - Creates initial `RunState` (`stage="PLANNED"`) populated with `ChildProgress(..., stage="PLANNED")` per planned child.
- `reconcile_interrupted_run(run_dir: Path, repo_root: Path, worktrees_root: Path, allowed_runs_root: Path | None = None) -> RunState`:
  - Loads `state.json` safely via `load_state(run_dir / "state.json", run_dir)` (validating containment if `allowed_runs_root` given).
  - Determines pending children (`pending = next_pending_children(state)`), total `n = len(state.children)`, resumed child index `k = (n - len(pending) + 1) if pending else n`.
  - Cleans up any stale worktree dirs in `worktrees_root / state.run_id / vid` for `vid in pending` via `remove_worktree_async(..., keep_branch=False)`.
  - Appends TWO hash-chained events to `run_dir / "events.jsonl"` via `append_event`:
    1. `"process stopped"` (`{"generation": state.generation, "pending": len(pending)}`)
    2. `"picked up again from generation {state.generation}, child {k} of {n}"` (`{"generation": state.generation, "child": k, "total": n}`)
  - Updates `resumed_count += 1` and saves `state.json` atomically (`save_state`), returning the reconciled `RunState`.
- `run_supervised_generation(...) -> tuple[RunState, GenerationOutcome]`:
  - Plans generation (`select_parents` + `SeededChooser` + `pick_strategy` -> `BreedSpec`s), OR if `existing_state` at same `generation` has `pending` children, resumes ONLY those pending children (`stage != "JUDGED"`), persisting `advance_child_stage(..., stage="JUDGED", ...)` + `append_event("child judged", ...)` atomically right as EACH child finishes!
  - Handles `KeepAwakeGuard()` cleanly while running.
  - Updates `survivor_ids`, `champion_id`, `best_fitness`, `plateau_count` (resets to 0 if champion improved over `best_fitness`, else increments by 1), appends `"generation completed"` event, sets `stage="JUDGED"`, saves `state.json` atomically!
- `run_evolution_loop(...) -> RunState`:
  - Wraps multi-generation loop inside `KeepAwakeGuard()`, initializes or resumes from `run_dir / "state.json"` (calling `reconcile_interrupted_run` if `state.json` exists and `stage != "COMPLETED"`), enforces `max_generations` and `time_budget_hours`, stops cleanly on completion marking `stage="COMPLETED"` and appending `"evolution completed"` event.

## 2. Update `src/darwin/cli.py` & `src/darwin/orchestrator/__init__.py`
- Export `escalation_hints`, `init_run_state`, `reconcile_interrupted_run`, `run_evolution_loop`, `run_supervised_generation` cleanly (isort-sorted `__all__`).
- In `src/darwin/cli.py`, add subcommands cleanly (`complexipy <= 10`, preserve `--version` and `config --path`):
  - `verify-chain --events <path> [--root <dir>]`: runs `verify_chain(...)`, prints JSON summary, returns `0` if valid else `1`.
  - `reconcile --run-dir <dir> [--worktrees <dir>]`: calls `reconcile_interrupted_run(...)`, prints JSON summary.
  - `evolve --run-id <id> [--generations <n>] [--population <n>] [--model <name>] [--budget-hours <f>]`: resolves paths safely under cwd (`resolve_safe_path`), loads config + baseline, runs `run_evolution_loop(...)`, prints final summary JSON! (Verify `S8707`: resolve CLI path args via `resolve_safe_path(..., Path.cwd())`!).

## 3. Create `tests/test_supervisor.py`
Test >= 90% coverage on `supervisor.py` & `cli.py` updates (all synchronous tests, mocked `breeder` / `worktree` / `evaluate_variant`):
- Test `escalation_hints` levels (0, 1, 2, 3+).
- Test `reconcile_interrupted_run`: simulate crash after child 0 of 3 (`g01-c00` is `JUDGED`, `g01-c01` and `g01-c02` are `PLANNED`), verify stale worktree cleanup called ONLY for pending children (`c01`, `c02`), verify `events.jsonl` contains `"process stopped"` and `"picked up again from generation 1, child 2 of 3"`, verify `verify_chain` returns `(True, ..., "ok")`!
- Test `run_supervised_generation` both fresh AND resuming with 1 already-`JUDGED` child skipped (assert already-judged child is NOT re-run!).
- Test `run_evolution_loop` across 2 generations + plateau counter + `COMPLETED` final state.
- Test CLI subcommands `verify-chain` (valid + tampered -> exit 1) and `reconcile` (`main(["verify-chain", ...])`).

## 4. Verify & Ledger
- Update `docs/tirion-ledger.md` (`05b-omega-supervisor`).
- Run `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`.
