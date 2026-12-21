# Fix `tests/test_supervisor.py` Import & Verify All Phase 5B-1 Gates

1. Inspect `tests/test_supervisor.py` lines 1–30 via `read_slice`:
   - `init_run_state` is exported from `darwin.orchestrator.supervisor` (NOT `darwin.orchestrator.state`). Fix line 9/10 cleanly and organize imports (`ruff check --fix src tests`).
2. Run ALL FOUR verification commands cleanly and fix ANY failure until ALL FOUR exit 0 (never edit `arena_fixtures/`, never use `# noqa`/`# nosec`/`# NOSONAR`, never run `git commit` or `git push`, keep functions `complexipy <= 10`):
   - `ruff check src tests`
   - `bandit -r src`
   - `complexipy src/darwin`
   - `python -m pytest -p no:asyncio --cov=darwin.orchestrator.supervisor --cov-branch --cov-report=term-missing --cov-fail-under=90 tests/test_supervisor.py tests/test_breeder_loop.py`
