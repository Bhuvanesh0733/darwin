# Phase 5B-2: CLI Subcommands, Supervisor Complexity Split, Tests & Ledger Cleanup

## MANDATORY FIRST STEP
Inspect ONLY these files via `read_slice`:
- `src/darwin/cli.py`
- `src/darwin/orchestrator/supervisor.py` (lines 340–438 only!)
- `src/darwin/config.py`
- `src/darwin/breeder/tirion_runner.py` (only `class TirionConfig`)
- `tests/test_cli.py`, `tests/test_orchestrator_state.py`

## Rules
- NEVER run `git commit`, `git push`, or `git checkout`! (Only read-only `git -c safe.directory=D:/Projects/Darwin show origin/main:docs/tirion-ledger.md` is allowed for ledger recovery).
- NEVER use `import subprocess`, `import random`, `# NOSONAR`, `# noqa`, `# nosec`, bare `except Exception`, or `@pytest.mark.asyncio`.
- Keep ALL functions `complexipy <= 10`, zero duplicated logic, shallow nesting.

## 1. Reduce `run_evolution_loop` Complexity (`src/darwin/orchestrator/supervisor.py`)
`run_evolution_loop` currently scores `complexipy = 22` (`> 15` fails CI!).
Extract 1–2 crisp cohesive private helpers cleanly (`_init_loop_state(...)` and `_advance_parent_pool(...)`) so `run_evolution_loop` drops below `complexipy <= 10` without changing behavior or breaking ANY test in `tests/test_supervisor.py`!

## 2. Clean & Complete `src/darwin/cli.py`
- Move all imports cleanly to module top.
- Split command handlers into small single-purpose helpers (`_cmd_config`, `_cmd_verify_chain`, `_cmd_reconcile`, `_cmd_evolve`, each `complexipy <= 8`) keeping `--version` and `config --path` behavior 100% intact.
- Resolve ALL path args safely under `Path.cwd()` via `resolve_safe_path`:
  - `verify-chain --events <path> [--root <dir>]`: verifies chain cleanly, prints `{"valid": ok, "count": count, "message": msg}`, returns `0` if valid else `1`.
  - `reconcile --run-dir <dir> [--worktrees <dir>] [--repo-root <dir>]`: default `--worktrees` = `.worktrees`, calls `reconcile_interrupted_run`, prints JSON summary.
  - `evolve --run-id <id> [--generations <n>] [--population <n>] [--concurrency <n>] [--model <name>] [--budget-hours <f>] [--base-branch <name>] [--baseline <path>] [--corpus <path>] [--fixtures <dir>] [--worktrees <dir>]`:
    - Default `--model` = `gemini-3.1-flash-lite`, `--baseline` = `runs/baseline.json`, `--corpus` = `.holdout/corpus.json`, `--fixtures` = `arena_fixtures`, `--worktrees` = `.worktrees`, `--base-branch` = `ancestor`.
    - Validates `run_dir = resolve_safe_path(Path("runs") / args.run_id, Path.cwd())` and other path args via `resolve_safe_path`.
    - Loads config (`load_config`) & applies CLI `population` / `concurrency` via `dataclasses.replace`, loads `baseline` via `load_baseline`, constructs `TirionConfig(model=args.model, timeout_s=updated_cfg.evolution.timeout_s, max_model_requests=10, allow_shell=False)` cleanly!
    - Invokes `run_evolution_loop(...)` cleanly matching its exact signature in `supervisor.py`, prints JSON summary (`run_id`, `generation`, `stage`, `champion_id`, `best_fitness`), returns `0` (`1` to stderr on `(FileNotFoundError, ValueError, KeyError, OSError)`).

## 3. Comprehensive Tests (`tests/test_cli.py` & `tests/test_orchestrator_state.py`)
Achieve >= 90% branch coverage on `cli.py`, `keep_awake.py`, `ledger.py`, and `state.py` cleanly:
- `tests/test_orchestrator_state.py`: keep existing tests + add tests for `KeepAwakeGuard` & `set_keep_awake` (both mocked `ctypes.windll` Windows path + `monkeypatch.setattr(sys, "platform", "linux")`), `advance_child_stage` invalid stage `ValueError`, `verify_chain` missing/empty file, malformed JSON, `seq mismatch`, `prev hash mismatch`, and tampered `sha256` (`hash mismatch`).
- `tests/test_cli.py`: keep existing tests + add thorough tests for `verify-chain` (valid exit 0 & tampered exit 1), `reconcile` (temp run dir), `evolve` (monkeypatching `run_evolution_loop` & using a temp `baseline.json` / `darwin.toml`), and invalid/traversal path error exit `1`!

## 4. Restore Clean `docs/tirion-ledger.md` & Verify ALL 4 Gates Exit 0
- Run `git -c safe.directory=D:/Projects/Darwin show origin/main:docs/tirion-ledger.md` to inspect prior ledger history cleanly, strip any garbled UTF-16 line (`04b4` / `04e` spacing artifact), write clean UTF-8 `docs/tirion-ledger.md` preserving all prior entries plus concise entries for `05a-orchestrator-state`, `05b-1-supervisor-core`, and `05b-2-cli-and-ledger`.
- Verify ALL FOUR exit 0 cleanly:
  1. `ruff check src tests`
  2. `bandit -r src`
  3. `complexipy src/darwin`
  4. `python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`
