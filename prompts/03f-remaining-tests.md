# Phase 3B: Complete Arena & Fitness Unit Tests (>= 90% coverage)

Overwrite `tests/test_arena.py` and `tests/test_fitness.py` to test all remaining branches in `src/darwin/arena/`. Do NOT edit `src/darwin/` files unless an actual bug is found, and do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`. Keep imports sorted cleanly for `ruff`.

## 1. Overwrite `tests/test_arena.py`
Test all remaining paths in `src/darwin/arena/`:
- **Sandbox (`sandbox.py`)**:
  - `resolve_safe_path`: sibling prefix (`tmp_path / "root_evil"` vs `tmp_path / "root"`) raises `ValueError`.
  - `build_restricted_env(pythonpath_entries=[tmp_path])`: sets `PYTHONPATH`.
  - `run_sandboxed_command`: real `[sys.executable, "-c", "import time; time.sleep(5)"]` with `timeout_s=0.1` returns `timed_out=True` and `returncode != 0`.
- **Tests Runner (`tests_runner.py`)**:
  - Mock `darwin.arena.tests_runner.run_sandboxed_command` (`AsyncMock`) and call synchronous `run_test_gates(...)` directly:
    - Without `.holdout/holdout_corpus.json` and `require_holdout=False`: returns `passed=True, holdout_passed=True`.
    - With `(tmp_path / ".holdout" / "holdout_corpus.json")` created:
      - Gate C `{"passed": 57, "failed": 0}` -> `passed=True, holdout_counts == {"passed": 57, "failed": 0}`.
      - Gate C `{"passed": 56, "failed": 1}` -> `passed=False, holdout_passed=False`.
      - Gate C non-zero returncode -> `passed=False, holdout_passed=False`.
      - Gate C invalid JSON stdout (`"not-json"`) -> `passed=False, holdout_passed=False`.
- **Benchmark (`bench.py`)**:
  - `runs <= 0` raises `ValueError`; corpus outside `repo_root` raises `ValueError`; invalid `target_module` raises `ValueError`.
  - Mock `darwin.arena.bench.run_sandboxed_command`: valid JSON returns `BenchmarkResult`; non-zero exit raises `RuntimeError`; bad JSON raises `RuntimeError`.
- **Complexity (`complexity.py`)**:
  - Measure real `Path("tests/fixtures/toy_parser.py")` (with `allowed_root=Path(".")`) -> positive `loc`.
  - Measure temp file `empty.py` with `"x = 1\n"` -> `functions == {}`, `max_function_complexity == 0`.
- **Sonar & Local Quality (`sonar.py`)**:
  - Create clean `clean.py` (`def f():\n    return 1\n`) and dirty `dirty.py` (`import os\nx = 1\n`) in `tmp_path`, call real `run_ruff_check`, `run_bandit_check`, and `measure_local_quality`: dirty has `ruff_issues >= 1`, `source == "local"`, clean has `ruff_issues == 0`, `bandit_issues == 0`.
  - Mock `darwin.arena.sonar.run_sandboxed_command`: test returncode `2` raises `RuntimeError` for both `run_ruff_check` and `run_bandit_check`, whitespace stdout returns `[]`, malformed JSON returns `[]`.
  - Test `SonarCloudClient` by monkeypatching `http.client.HTTPSConnection`:
    - Verify Bearer token header set when `token="tok"`, host `"sonarcloud.io"`.
    - `fetch_quality_gate(branch="main")` verifies query uses `projectKey` & `branch`.
    - `fetch_open_issues(branch="main")` verifies `/api/issues/search` and returns `issues` list.
    - `fetch_measures(branch="main")` verifies `/api/measures/component` and returns `{metric: value}` dict.
    - HTTP response `status=500, reason="Server Error"` raises `RuntimeError` and still closes connection.
- **Evaluator (`evaluator.py`)**:
  - Using `tmp_path / "wt"`, `tmp_path / "repo"`, `targets/toy.py`, real `BaselineMetrics(100.0, 20, 10, 1, 0)`, and `load_config()`:
    - Predator-killed variant (`"import json\ndef parse(s):\n    return json.loads(s)\n"`): `alive=False, predator.alive=False, tests is None`.
    - Passing Predator + failing `run_test_gates` (monkeypatched): `alive=False, predator.alive=True, fitness.gates_passed=False`.
    - Passing Predator + passing `run_test_gates` + mocked `run_variant_benchmark` (with real `measure_complexity` & `measure_local_quality`): `alive=True, fitness.gates_passed=True, fitness.total > 0`.

## 2. Overwrite `tests/test_fitness.py`
- Remove unused imports cleanly.
- Test `load_baseline` on BOTH real `Path("runs/baseline.json")` (checking `median_ms > 0`) and a synthetic temp JSON.
- Test `compute_fitness`:
  - `gates_passed=False`, `None` components, and `median_ms <= 0` return `gates_passed=False, total=0.0`.
  - `eff_cx <= 0` gives `complexity_score == 1.0`.
  - Clean fast variant (`median_ms=25.0`, `ruff=0, bandit=0, sonar=0`) has `speedup == 4.0`, `sonar_score == 1.0`, `total > 0.7`.
  - Issues reduce `sonar_score` (`ruff=1, bandit=1, sonar=1` -> `weighted=6` -> `sonar_score == 1 / 2.5`).
- Test `pareto_front`:
  - Ignores dead (`alive=False`) or incomplete results.
  - Keeps 2+ non-dominated trade-off specialists (faster vs simpler vs cleaner), drops strictly dominated variant, sorts descending by `fitness.total`.

## 3. Ledger & Final Checks
- Append row/entry for `03f-remaining-tests` to `docs/tirion-ledger.md`.
- Run: `ruff check src tests` and `bandit -r src` and `python -m pytest --cov=darwin --cov-branch --cov-report=term-missing`.
