# Focused Polish: Fix `tests/test_evaluator.py` & Complete `tests/test_arena.py`

Read the existing files first (`read_slice`), patch ONLY `tests/test_evaluator.py`, `tests/test_arena.py`, and `docs/tirion-ledger.md`. Do NOT edit `src/` and do NOT run `git commit`. Never use `# NOSONAR`, `# noqa`, `# nosec`.

## 1. Fix `tests/test_evaluator.py`
- Import `import darwin.arena.models as arena_models` (do NOT import `TestRunResult` directly at module level, avoiding pytest collection warning), `from darwin.arena.evaluator import evaluate_variant`, `from darwin.arena.tests_runner import run_test_gates`, `from darwin.config import load_config`, `from darwin.predator.models import PredatorVerdict`.
- Remove the fake local `load_config()` function; use real `cfg = load_config()` (`cfg.fitness` is a `FitnessConfig`).
- In `test_evaluate_variant_predator_test_fail_and_pass`:
  - Replace `TestRunResult(...)` and `BenchmarkResult(...)` and `BaselineMetrics(...)` with `arena_models.TestRunResult(...)`, `arena_models.BenchmarkResult(...)`, `arena_models.BaselineMetrics(...)`.
  - Keep Case A (Predator kills), Case B (Test fail), Case C (All pass -> assert `res.alive is True`, `res.tests.passed is True`, `res.fitness.speedup == 4.0`, `res.fitness.total > 0.7`).
- In `test_run_test_gates_sync_and_holdout_branches(tmp_path)`:
  - Create `(tmp_path / ".holdout" / "holdout_corpus.json")` (parent `.mkdir()`).
  - Patch `darwin.arena.tests_runner.run_sandboxed_command` (`AsyncMock`):
    - Case 1 (pass): side_effect `[CommandResult(0, "", "", False, 1.0), CommandResult(0, "", "", False, 1.0), CommandResult(0, '{"passed": 57, "failed": 0}', "", False, 1.0)]` -> `run_test_gates(tmp_path, tmp_path, "targets.tangled_json", 1, require_holdout=True)` returns `passed is True, holdout_counts == {"passed": 57, "failed": 0}`.
    - Case 2 (holdout fail count): 3rd `CommandResult(0, '{"passed": 56, "failed": 1}', "", False, 1.0)` -> `passed is False, holdout_passed is False`.
    - Case 3 (holdout exit 1): 3rd `CommandResult(1, "", "err", False, 1.0)` -> `passed is False, holdout_passed is False`.
    - Case 4 (bad JSON): 3rd `CommandResult(0, "not-json", "", False, 1.0)` -> `passed is False, holdout_passed is False`.

## 2. Polish `tests/test_arena.py`
- Remove unused `from darwin.arena.models import TestRunResult` line 57.
- In `test_run_test_gates_sync_and_holdout`: make it synchronous (`def test_run_test_gates_sync_and_holdout`, remove `@pytest.mark.asyncio` / `async` because `run_test_gates` calls `asyncio.run` internally), and call `res = run_test_gates(tmp_path, tmp_path, "targets.toy", 1, require_holdout=False)` with `mock_run.return_value = CommandResult(0, "", "", False, 1.0)` and assert `res.passed is True`.
- In `test_run_variant_benchmark_all_paths`: also test valid JSON stdout (`CommandResult(0, '{"median_ms": 12.5, "min_ms": 10.0, "max_ms": 15.0, "throughput_mb_s": 1.6}', "", False, 1.0)`) returning `BenchmarkResult.median_ms == 12.5`, and malformed JSON (`CommandResult(0, "bad", "", False, 1.0)`) raising `RuntimeError`.
- In `test_sonar_local_quality_real_and_mocked`: also test `run_bandit_check`: returncode 2 raises `RuntimeError`, empty stdout `"  "` returns `[]`, invalid JSON `"{"` returns `[]`, valid JSON `'{"results": [{"id": 1}]}'` returns `[{"id": 1}]`; plus `run_ruff_check` empty `"  "` & invalid JSON `"{bad"` return `[]`.
- In `test_sonarcloud_client`: add tests for `fetch_quality_gate("main")` (`/api/qualitygates/project_status` with `projectKey=p`), `fetch_measures("main")` (`/api/measures/component` returning `{metric: value}`), unauthenticated client (`token=None`), and HTTP `status=500` raising `RuntimeError` while still calling `close()`.

## 3. Ledger & Final Checks
- Append `03i-tests-polish` entry to `docs/tirion-ledger.md`.
- Run `ruff check src tests && bandit -r src && python -m pytest --cov=darwin --cov-branch --cov-report=term-missing` and fix any test issues cleanly.
