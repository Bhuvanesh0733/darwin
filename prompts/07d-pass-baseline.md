# Phase 7D: Forward Real `baseline` Through `_run_pending_children` in `supervisor.py`

NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

Read `src/darwin/orchestrator/supervisor.py` lines 230–270 and 370–400 via `read_slice`.
1. Add `baseline: Any = None` parameter to `_run_pending_children(...)` and pass `baseline=baseline` (NOT `baseline=None`!) into `_run_single_child_eval(...)`.
2. In `run_supervised_generation(...)`, pass `baseline=baseline` into `_run_pending_children(...)`.
3. Also check `src/darwin/breeder/breeder.py` line 100 (`list_changed_files_async`): confirm `spec.worktree_path` matches the signature (if safe, leave `breeder.py` untouched).
4. Run `ruff check src tests && complexipy src/darwin/orchestrator/supervisor.py && python -m pytest -p no:asyncio tests/test_supervisor.py` and confirm exit 0!
