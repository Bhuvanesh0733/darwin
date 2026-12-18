# Phase 3B Final Tests: Complete `tests/test_arena.py` & `tests/test_fitness.py`

Overwrite ONLY `tests/test_arena.py` and `tests/test_fitness.py` (keep `tests/test_sandbox.py` and `tests/test_tests_runner.py` as-is), update `docs/tirion-ledger.md`, and run checks.
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`, or broad `except Exception`. Sort imports cleanly so `ruff check src tests` exits 0.

## 1. Overwrite `tests/test_arena.py`
Include all of these tests cleanly:
1. `test_resolve_safe_path_and_env(tmp_path)`:
   - `resolve_safe_path`: accepts child file, rejects `../` and sibling prefix `root_evil`.
   - `build_restricted_env(pythonpath_entries=[tmp_path])` sets `PYTHONPATH`.
2. `test_run_sandboxed_command_timeout`:
   - `asyncio.run(run_sandboxed_command([sys.executable, "-c", "import time; time.sleep(5)"], cwd=Path("."), allowed_root=Path("."), timeout_s=0.1))` returns `timed_out=True` and `returncode != 0`.
3. `test_run_test_gates_sync_and_holdout(tmp_path, monkeypatch)`:
   - Monkeypatch `darwin.arena.tests_runner.run_sandboxed_command` with async helper returning `CommandResult`:
     - Missing `.holdout/holdout_corpus.json` with `require_holdout=False`: `run_test_gates(...)` returns `passed=True, holdout_passed=True`.
     - Create `(tmp_path / ".holdout" / "holdout_corpus.json")`:
       - Gate C stdout `'{"passed": 57, "failed": 0}'` -> `passed=True, holdout_counts == {"passed": 57, "failed": 0}`.
       - Gate C stdout `'{"passed": 56, "failed": 1}'` -> `passed=False, holdout_passed=False`.
       - Gate C `returncode=1` -> `passed=False, holdout_passed=False`.
       - Gate C stdout `'not-json'` -> `passed=False, holdout_passed=False`.
4. `test_run_variant_benchmark_all_paths(tmp_path, monkeypatch)`:
   - Reject `runs=0` (`ValueError`), corpus outside `tmp_path` (`ValueError`), invalid `target_module="bad/mod"` (`ValueError`).
   - With valid `corpus = tmp_path / "c.json"` (`corpus.write_text("{}")`), monkeypatch `darwin.arena.bench.run_sandboxed_command`:
     - Valid JSON `{"median_ms": 12.5, "min_ms": 10.0, "max_ms": 15.0, "throughput_mb_s": 1.6}` returns `BenchmarkResult` with `median_ms == 12.5`.
     - `returncode=1` raises `RuntimeError`.
     - Invalid JSON raises `RuntimeError`.
5. `test_measure_complexity_toy_and_empty(tmp_path)`:
   - `measure_complexity(Path("tests/fixtures/toy_parser.py"), Path("."))` returns `loc > 0`.
   - `empty = tmp_path / "empty.py"` (`"x = 1\n"`) returns `functions == {}`, `max_function_complexity == 0`.
6. `test_sonar_local_quality_real_and_mocked(tmp_path, monkeypatch)`:
   - Write `clean.py` (`"def f() -> int:\n    return 1\n"`) and `dirty.py` (`"import os\n\nx = 1\n"`).
   - Call real `measure_local_quality(clean, tmp_path)` -> `ruff_issues == 0, bandit_issues == 0, source == "local"`.
   - Call real `run_ruff_check(dirty, tmp_path)` -> `len >= 1`.
   - Monkeypatch `darwin.arena.sonar.run_sandboxed_command`:
     - `returncode=2` -> `RuntimeError` for `run_ruff_check` and `run_bandit_check`.
     - `returncode=0, stdout="   "` -> `[]` for both.
     - `returncode=0, stdout="{bad"` -> `[]` for both.
     - `returncode=0, stdout='{"results": [{"issue": 1}]}'` for `run_bandit_check` -> `[{"issue": 1}]`.
7. `test_sonarcloud_client(monkeypatch)`:
   - Fake `HTTPSConnection` class capturing `(host, timeout)`, recording `(method, url, headers)`, `closed` flag, returning configured `(status, reason, json_bytes)`.
   - Monkeypatch `http.client.HTTPSConnection`.
   - Verify `SonarCloudClient(project_key="p", token="tok")`:
     - `fetch_quality_gate("main")` uses `projectKey=p` and `Authorization: Bearer tok`.
     - `fetch_open_issues("main")` returns `issues` list from `/api/issues/search`.
     - `fetch_measures("main")` returns `{metric: value}` from `/api/measures/component`.
     - HTTP `500` raises `RuntimeError` and calls `conn.close()`.
8. `test_evaluate_variant_paths(tmp_path, monkeypatch)`:
   - Setup `wt = tmp_path / "wt"`, `repo = tmp_path / "repo"`, `(wt / "targets").mkdir(parents=True)`, `repo.mkdir()`, `corpus = repo / "corpus.json"`, `corpus.write_text("{}")`, `baseline = BaselineMetrics(100.0, 20, 10, 1, 0)`, `cfg = load_config()`.
   - Predator-killed code `"import json\ndef parse(s):\n    return json.loads(s)\n"`: `alive is False, predator.alive is False, tests is None, fitness.gates_passed is False`.
   - Failed-test code `"def parse(s):\n    return s\n"` with monkeypatched `darwin.arena.evaluator.run_test_gates` returning failed `TestRunResult`: `alive is False, predator.alive is True, fitness.gates_passed is False`.
   - Passing code with monkeypatched `run_test_gates` (pass) & `run_variant_benchmark` (`median_ms=25.0`, real `measure_complexity` & `measure_local_quality`): `alive is True, fitness.gates_passed is True, fitness.speedup == 4.0, fitness.total > 0.7`.

## 2. Overwrite `tests/test_fitness.py`
1. `test_load_baseline_real_and_tmp(tmp_path)`:
   - `load_baseline(Path("runs/baseline.json"), Path("."))` returns `median_ms > 0`.
   - Temp JSON with extra keys loads without error.
2. `test_compute_fitness_cases()`:
   - `gates_passed=False`, `None` components, and `median_ms=0.0` each return `gates_passed=False, total=0.0`.
   - Fast zero-complexity zero-issue variant (`median_ms=25.0`, `total_complexity=0`, `max_function_complexity=0`, `ruff=0, bandit=0, sonar=0`, `baseline=BaselineMetrics(100.0, 20, 10)`, `weights=FitnessConfig(0.5, 0.3, 0.2)`) gives `speedup == 4.0`, `speed_score == 0.8`, `complexity_score == 1.0`, `sonar_score == 1.0`, `total == 0.9`.
   - Non-zero complexity & issues (`total_complexity=20, max_function_complexity=10`, `ruff=1, bandit=1, sonar=1`) reduces `complexity_score` to `0.5` and `sonar_score` to `1.0 / 2.5`.
3. `test_pareto_front_filtering_and_sorting()`:
   - Excludes `alive=False` and `gates_passed=False` results.
   - Keeps 3 trade-off specialists (speed `10ms, cx=30, ruff=2, total=0.75`; quality `20ms, cx=20, ruff=0, total=0.85`; balanced `15ms, cx=15, ruff=1, total=0.80`), removes strictly dominated (`30ms, cx=40, ruff=5, total=0.40`), returns sorted descending `[0.85, 0.80, 0.75]`.

## 3. Ledger & Verification
- Append one row/entry for `03g-arena-tests-final` to `docs/tirion-ledger.md`.
- Run `ruff check src tests && bandit -r src && python -m pytest --cov=darwin --cov-branch --cov-report=term-missing` and fix any test errors until all pass.
