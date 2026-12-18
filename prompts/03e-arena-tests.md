# Phase 3B Tests: Complete `tests/test_arena.py` & `tests/test_fitness.py`

Write comprehensive unit tests for `src/darwin/arena/` to reach >= 90% coverage across `src/darwin/arena/`, fix one tiny boolean in `evaluator.py`, fix `ruff` imports, and verify all checks.
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

## 1. Small Source Fix (`src/darwin/arena/evaluator.py`)
- Line 40 (`if not tests.passed:`): set `alive=False` in `EvaluationResult(variant_id, False, predator, tests, None, None, None, FitnessBreakdown(0.0, 0.0, 0.0, 0.0, 0.0, False))` so `alive` consistently reflects surviving all hard gates while `predator.alive` distinguishes cheat kills from test failures.

## 2. Rewrite `tests/test_arena.py`
Keep imports sorted cleanly (`ruff` passes). Include fast, self-contained tests covering every module:
- **Sandbox (`sandbox.py`)**:
  - `resolve_safe_path`: valid relative/child path, sibling prefix traversal (`root_evil`) raises `ValueError`, `../` raises `ValueError`.
  - `validate_module_name`: valid dotted module (`targets.tangled_json`), invalid paths (`targets/tangled_json.py`, `bad;cmd`, `1abc`) raise `ValueError`.
  - `build_restricted_env`: verify `OPENAI_API_KEY` / `SONAR_TOKEN` in `os.environ` (via `monkeypatch.setenv`) are stripped, while `PYTHONPATH` and `extra_env` are set.
  - `run_sandboxed_command`: real `[sys.executable, "-c", "print('ok')"]` succeeds; invalid command raises `ValueError`; slow script (`import time; time.sleep(5)`) with `timeout_s=0.1` sets `timed_out=True`.
- **Tests Runner (`tests_runner.py`)**:
  - `module_name_from_path`: `"targets/tangled_json.py"` -> `"targets.tangled_json"`, `"targets/spy.py"` -> `"targets.spy"`, `"targets\\a.py"` -> `"targets.a"`.
  - `run_test_gates` (monkeypatching `darwin.arena.tests_runner.run_sandboxed_command` async function):
    - Gate A fails -> `(passed=False, public_passed=False)`.
    - Gate A passes, Gate B fails -> `(passed=False, public_passed=True, fuzz_passed=False)`.
    - `require_holdout=True` with missing `.holdout/holdout_corpus.json` -> `holdout_passed=False`.
    - When `tmp_path / ".holdout" / "holdout_corpus.json"` exists: test holdout pass (`{"passed": 57, "failed": 0}`), holdout fail (`{"passed": 56, "failed": 1}`), holdout non-zero exit, and bad JSON stdout.
- **Benchmark (`bench.py`)**:
  - Test `runs <= 0` raises `ValueError`, corpus outside `repo_root` raises `ValueError`, invalid `target_module` raises `ValueError`.
  - Mock `run_sandboxed_command`: test valid JSON returning `BenchmarkResult`, non-zero exit raising `RuntimeError`, malformed JSON raising `RuntimeError`.
- **Complexity (`complexity.py`)**:
  - Measure real `tests/fixtures/toy_parser.py` -> positive `loc`, `ComplexityResult`.
  - Measure a temp file without functions -> `max_function_complexity == 0`, `functions == {}`.
- **Sonar & Local Quality (`sonar.py`)**:
  - Test `run_ruff_check`, `run_bandit_check`, and `measure_local_quality` on a clean temp file (`0` issues) AND on a dirty temp file (`unused = 1` + unused import -> `ruff_issues > 0`).
  - Mock `darwin.arena.sonar.run_sandboxed_command` to cover returncode 2 (`RuntimeError`) and bad JSON stdout (`[]`).
  - Test `SonarCloudClient` by monkeypatching `http.client.HTTPSConnection`: verify `Authorization: Bearer ...` header when token set, `projectKey` param on `fetch_quality_gate(branch="main")`, `fetch_open_issues(branch="main")`, `fetch_measures(branch="main")`, and HTTP `status >= 400` raising `RuntimeError`.
- **Evaluator (`evaluator.py`)**:
  - Create temp worktree + repo dirs (`tmp_path / "wt"`, `tmp_path / "repo"`) with `targets/toy.py` and `corpus.json`:
    - Predator-killed variant (`import json\njson.loads(x)`) returns `alive=False`, `predator.alive=False`, `tests is None`.
    - Test-failing variant (monkeypatch `run_test_gates` -> failed) returns `alive=False`, `predator.alive=True`, `fitness.gates_passed=False`.
    - Passing variant (monkeypatch `run_test_gates`, `run_variant_benchmark`, keep real `measure_complexity` & `measure_local_quality`) returns `alive=True`, `fitness.gates_passed=True`, `fitness.total > 0`.

## 3. Expand `tests/test_fitness.py`
- Fix unused imports (`ruff` clean).
- Test `load_baseline` against BOTH real `runs/baseline.json` (in repo root!) and valid/missing temp JSON files.
- Test `compute_fitness`:
  - `gates_passed=False`, `None` inputs, `median_ms <= 0` -> zeroed `FitnessBreakdown(..., gates_passed=False)`.
  - Improved speed, zero complexity (`eff_cx <= 0` -> `complexity_score == 1.0`), zero vs multiple ruff/bandit/sonar issues -> exact expected scores and weighted `total`.
- Test `pareto_front`:
  - Excludes dead / failed-gate / incomplete results.
  - Keeps speed specialist, complexity specialist, quality specialist while removing strictly dominated candidates, and sorts descending by `fitness.total`.

## 4. Ledger & Final Checks
- Update `docs/tirion-ledger.md` with session `03e-arena-tests`.
- Run and make sure ALL pass cleanly:
  - `ruff check src tests`
  - `bandit -r src`
  - `complexipy src/darwin/arena`
  - `python -m pytest --cov=darwin --cov-branch --cov-report=term-missing`
