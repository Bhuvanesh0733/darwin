# Phase 5B: Implement Supervised Evolution Orchestrator & CLI Subcommands

## MANDATORY FIRST STEP
Before modifying or creating any file, call `read_slice` on ALL existing files you will call or modify:
- `src/darwin/orchestrator/__init__.py`, `models.py`, `state.py`, `ledger.py`, `keep_awake.py`, `supervisor.py`
- `src/darwin/breeder/models.py`, `worktree.py`, `breeder.py`, `selection.py`, `strategies.py`, `chooser.py`, `tirion_runner.py`
- `src/darwin/arena/models.py`, `fitness.py`, `sandbox.py`
- `src/darwin/config.py`, `src/darwin/cli.py`
- `tests/test_supervisor.py`, `tests/test_cli.py`, `tests/test_orchestrator_state.py`

## Rules
- NEVER run `git commit` or `git push`.
- NEVER use `import subprocess`, `import random`, `# NOSONAR`, `# noqa`, `# nosec`, bare `except Exception`, or `pytest.mark.asyncio` (keep ALL tests synchronous via `asyncio.run(...)` or sync wrappers).
- Keep functions small (`complexipy` <= 10, shallow nesting, zero duplicated logic).
- Validate ALL path inputs via `resolve_safe_path(..., allowed_root)`.
- Delete leftover temporary file `docs/tirion-ledger.md.bak` if it exists. Do NOT create `.bak` files.

## 1. Reuse `breeder.py` Cleanly (Zero Duplication)
If `supervisor.py` runs children individually so per-child state persists right after each child finishes:
- Expose clean public helpers in `src/darwin/breeder/breeder.py` (e.g. `plan_generation_specs(...)` / `breed_single_child_async(...)`) if currently private (`_build_child_spec_and_prompt`, `_run_single_child`), keeping existing `run_generation` / `run_generation_async` behavior & signatures 100% intact for `tests/test_breeder_loop.py`.
- Note how `remove_worktree_async` in `worktree.py`, `append_event(events_path, run_dir, event, payload)` in `ledger.py`, and `verify_chain(events_path, run_dir) -> (ok, count, reason)` actually sign their parameters! Match their EXACT parameter signatures.

## 2. Finish `src/darwin/orchestrator/supervisor.py` (NO `pass` stubs!)
Replace the partial draft in `src/darwin/orchestrator/supervisor.py` cleanly:
- `escalation_hints(plateau_count: int) -> list[str]`:
  - `0` -> `[]`
  - `1` -> `["cursor slicing", "precompiled regex"]`
  - `2` -> `["jump dispatch table", "complexipy <= 8"]`
  - `>= 3` -> `["C-speed str.find string scanning", "chunk escape table", "zero extra allocations"]`
- `init_run_state(run_id: str, generation: int, target_rel_path: str, base_branch: str, baseline: BaselineMetrics, specs: list[BreedSpec], parent_branches: dict[str, str], strategy_stats: dict[str, StrategyStats], best_fitness: float = 0.5, plateau_count: int = 0, resumed_count: int = 0) -> RunState`:
  - Uses dataclass attributes cleanly (`spec.variant_id`, `spec.branch_name`, `spec.strategy`), `stage="PLANNED"`, `ChildProgress(..., stage="PLANNED")` per planned spec.
- `reconcile_interrupted_run(run_dir: Path, repo_root: Path, worktrees_root: Path, allowed_runs_root: Path | None = None) -> RunState`:
  - Validates `run_dir` under `allowed_runs_root` (when given) via `resolve_safe_path`.
  - Loads `state.json` via `load_state(run_dir / "state.json", run_dir)`.
  - Finds `pending = next_pending_children(state)`, `n = len(state.children)`, `k = (n - len(pending) + 1) if pending else n`.
  - For each `vid in pending`, calls `remove_worktree_async` cleanly using its exact signature from `worktree.py` (removing any stale worktree directory for pending interrupted children, ignoring non-existent dirs gracefully without bare `except Exception`).
  - Appends two events to `run_dir / "events.jsonl"` via `append_event(events_path, run_dir, event, payload)`:
    1. `"process stopped"` (`{"generation": state.generation, "pending": len(pending)}`)
    2. `f"picked up again from generation {state.generation}, child {k} of {n}"` (`{"generation": state.generation, "child": k, "total": n}`)
  - Increments `resumed_count` via `replace(...)`, persists atomically via `save_state`, returns updated `RunState`.
- `run_supervised_generation(...) -> tuple[RunState, GenerationOutcome]`:
  - Supports both fresh generation start AND resuming an interrupted `existing_state` at the same generation!
  - Already-`JUDGED` children in `existing_state` MUST NOT be re-run; only `next_pending_children(state)` execute.
  - Passes `escalation_hints(state.plateau_count)` when building hints/extra directives.
  - Accepts injectable async `child_runner` (defaulting to breeder's child runner) so tests run fast and deterministically without spawning Tirion/git.
  - Right as EACH child finishes, atomically updates `state` via `advance_child_stage(..., ChildProgress(..., stage="JUDGED", ...))` + `save_state(...)` AND appends `"child judged"` event to `events.jsonl`!
  - Computes generation outcome cleanly: updates `survivor_ids`, `champion_id`, `best_fitness`, `plateau_count` (resets to `0` if champion beat prior `best_fitness`, else increments by `1`), appends `"generation completed"`, marks `state.stage = "JUDGED"`, saves `state.json` atomically, returns `(state, outcome)`.
- `run_evolution_loop(...) -> RunState`:
  - Runs inside `with KeepAwakeGuard():` so Windows stays awake during overnight runs.
  - Creates `run_dir` safely; if `state.json` exists with `stage != "COMPLETED"`, calls `reconcile_interrupted_run(...)` and resumes from saved generation/state; otherwise starts at generation 1.
  - Loops up to `max_generations` and `time_budget_hours` (using `time.monotonic()`). Uses `base_branch` / surviving parent branches across generations.
  - On completion (or budget exhaustion), updates `stage = "COMPLETED"`, appends `"evolution completed"` event, saves `state.json` atomically, returns final `RunState`.

## 3. Update `src/darwin/orchestrator/__init__.py` & `src/darwin/cli.py`
- Export `escalation_hints`, `init_run_state`, `reconcile_interrupted_run`, `run_evolution_loop`, `run_supervised_generation` cleanly (isort-sorted `__all__`).
- In `src/darwin/cli.py` (`complexipy <= 10` — decompose cleanly into small helper functions!):
  - Preserve `--version` and `config --path`.
  - `verify-chain --events <path> [--root <dir>]`: validates paths via `resolve_safe_path`, calls `ok, count, msg = verify_chain(events_path, safe_root)`, prints JSON `{"valid": ok, "count": count, "message": msg}`, returns `0` if `ok` else `1`.
  - `reconcile --run-dir <dir> [--worktrees <dir>] [--repo-root <dir>]`: resolves paths safely under `Path.cwd()`, calls `reconcile_interrupted_run(...)`, prints JSON summary, returns `0`.
  - `evolve --run-id <id> [--generations <n>] [--population <n>] [--concurrency <n>] [--model <name>] [--budget-hours <f>] [--base-branch <name>] [--baseline <path>]`: validates `--run-id` and paths safely via `resolve_safe_path(..., Path.cwd())`, loads config + baseline, invokes `run_evolution_loop(...)`, prints JSON summary (`run_id`, `generation`, `stage`, `champion_id`, `best_fitness`), returns `0` (return `1` cleanly with stderr message on expected ValueError/FileNotFoundError/OSError).

## 4. Comprehensive Tests (`tests/test_supervisor.py` & `tests/test_orchestrator_state.py`)
Achieve >= 90% branch coverage on `supervisor.py`, `cli.py`, `keep_awake.py`, `ledger.py`, and `state.py` (NO `@pytest.mark.asyncio`, NO unexecuted pass assertions!):
- `keep_awake.py`: test `KeepAwakeGuard` and `set_keep_awake` on non-win32 (`monkeypatch.setattr(sys, "platform", "linux")`) and mocked `ctypes.windll` (`monkeypatch`).
- `state.py` & `ledger.py`: test `advance_child_stage` invalid stage ValueError, `verify_chain` on missing/empty file, malformed JSON, `seq mismatch`, `prev hash mismatch`, and tampered `sha256` (`hash mismatch`).
- `escalation_hints`: test levels 0, 1, 2, 3+.
- `reconcile_interrupted_run`: real `state.json` + `events.jsonl` where `g01-c00` is `JUDGED` and `g01-c01`, `g01-c02` are `PLANNED`; assert mocked `remove_worktree_async` runs ONLY for `c01` & `c02`, assert `events.jsonl` contains `"process stopped"` and `"picked up again from generation 1, child 2 of 3"`, assert `verify_chain(...) == (True, 2, "ok")`, assert `resumed_count == 1`.
- `run_supervised_generation`: test fresh 2-child run AND resume run skipping already-`JUDGED` `c00` (assert `c00` is NOT passed to `child_runner`).
- `run_evolution_loop`: test 2-generation loop updating champion & plateau counter, resume from interrupted state, and `COMPLETED` final stage.
- CLI: test `verify-chain` (valid exit 0 & tampered exit 1), `reconcile`, and `evolve` (mocking `run_evolution_loop` / `load_baseline` cleanly via `monkeypatch`).

## 5. Ledger & Final Verification
- Run `git -c safe.directory=D:/Projects/Darwin show HEAD:docs/tirion-ledger.md` to recover prior ledger history, clean out any garbled UTF-16 line, write clean UTF-8 `docs/tirion-ledger.md` containing prior entries plus `05a-orchestrator-state` and `05b-omega-supervisor`, and delete `docs/tirion-ledger.md.bak` if present.
- Run ALL checks and ensure ALL pass with exit code 0:
  - `ruff check src tests`
  - `bandit -r src`
  - `complexipy src/darwin`
  - `python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`
