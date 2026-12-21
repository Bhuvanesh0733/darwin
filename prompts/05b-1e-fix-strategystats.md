# Fix Duplicate `StrategyStats` & Verify Phase 5B-1

Read `src/darwin/orchestrator/models.py`, `src/darwin/orchestrator/state.py`, and `src/darwin/breeder/models.py` via `read_slice`.
NEVER run ANY git command (`git commit`, `git checkout`, `git status`, etc.).

1. In `src/darwin/orchestrator/models.py`: remove the duplicate `class StrategyStats` definition and import `StrategyStats` directly from `darwin.breeder.models` cleanly (zero duplicated models!).
2. In `src/darwin/orchestrator/state.py`: import `StrategyStats` from `darwin.breeder.models` cleanly (or `.models`, since `.models` re-exports it cleanly) so `state_from_dict` deserializes `StrategyStats(**st)` cleanly whether fields are `(attempts, wins, avg_fitness)` etc.
3. Also read `src/darwin/orchestrator/supervisor.py` lines 405–435 (`_init_or_resume_loop` or `run_evolution_loop` cleanup if needed) only if any test fails; otherwise leave working `supervisor.py` untouched!
4. Run ALL FOUR verification commands cleanly and confirm ALL FOUR exit 0:
   - `ruff check src tests`
   - `bandit -r src`
   - `complexipy src/darwin`
   - `python -m pytest -p no:asyncio --cov=darwin.orchestrator.supervisor --cov-branch --cov-report=term-missing --cov-fail-under=90 tests/test_supervisor.py tests/test_orchestrator_state.py tests/test_breeder_loop.py`
