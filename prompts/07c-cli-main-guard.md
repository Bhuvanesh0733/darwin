# Phase 7C: Add `__main__` Guard to `cli.py` & Forward Subprocess Logs in `workflow.mjs`

NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

1. In `src/darwin/cli.py`:
   - Append at module bottom:
     ```python
     if __name__ == "__main__":
         raise SystemExit(main())
     ```
2. In `orchestrator/workflow.mjs`:
   - In `runTool` (`darwin_run_generation`): print `if (res.stdout) process.stdout.write(res.stdout);` and `if (res.stderr) process.stderr.write(res.stderr);` so live evolution progress and any Python errors are visible in `run_night.sh` logs!
   - Also forward `corpus` in `planTool`? No, `planTool` only calls `reconcile`.
3. In `src/darwin/orchestrator/supervisor.py`:
   - In `_run_pending_children`: print a concise live progress line (`print(f"[darwin] gen={state.generation} child={vid} strategy={strategy} alive={eval_res.alive} speedup={eval_res.fitness.speedup:.2f}x fit={eval_res.fitness.total:.4f}", flush=True)`) so live overnight runs show real-time progress!
4. Run `ruff check src tests && python -m pytest -p no:asyncio tests/test_cli.py tests/test_supervisor.py` and confirm exit 0!
