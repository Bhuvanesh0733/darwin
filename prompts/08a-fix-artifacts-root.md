# Phase 8A: Fix `artifacts_root` (Never Write Into `arena_fixtures/`), Fast Retry & Kill Reason

NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

Read `src/darwin/cli.py` (lines 55–100) and `src/darwin/orchestrator/supervisor.py` (lines 165–240) via `read_slice`.
1. In `src/darwin/cli.py` (`_cmd_evolve`):
   - **CRITICAL**: Change `artifacts_root=fixtures_dir` to `artifacts_root=run_dir / "artifacts"` (NEVER pass `arena_fixtures` as `artifacts_root` — `arena_fixtures/` is strictly immutable!).
   - Set `timeout_s=min(120, updated_config.evolution.timeout_s)` and `max_retries=1` in `TirionConfig(...)` so transient provider capacity spikes fail fast overnight instead of stalling generations.
2. In `src/darwin/orchestrator/supervisor.py` (`_build_child_judged_payload`):
   - When `not eval_res.alive`, populate `killed_reason` from `eval_res.predator.cause_of_death` if present, else `eval_res.tests.error_summary` (check `TestGateResult` field name cleanly — or `f"tests failed (public={eval_res.tests.public_passed}, fuzz={eval_res.tests.fuzz_passed}, holdout={eval_res.tests.holdout_passed})"` if `eval_res.tests` exists else `"failed"`).
3. Run `ruff check src tests && complexipy src/darwin && python -m pytest -p no:asyncio tests/test_cli.py tests/test_supervisor.py` and confirm exit 0!
