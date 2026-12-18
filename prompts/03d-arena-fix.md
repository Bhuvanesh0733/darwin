# Phase 3B Polish: Fix Bugs, Implement Missing Methods, and Add Arena + Fitness Tests

Make surgical fixes to `src/darwin/arena/` and complete `tests/test_arena.py` and `tests/test_fitness.py`.
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`, `subprocess`, or `urllib.request.urlopen`.

## 1. Fixes in `src/darwin/arena/`
- `src/darwin/arena/sandbox.py`:
  - Fix `resolve_safe_path(path, allowed_root)`: replace `str(abs_path).startswith(str(abs_root))` with `abs_path.is_relative_to(abs_root)` (fixes sibling-prefix path traversal).
  - Add `validate_module_name(target_module: str) -> str`: raises `ValueError` if not matching `^[A-Za-z_][A-Za-z0-9_.]*$`, returns `target_module`.
  - In `run_sandboxed_command`, use `env if env is not None else build_restricted_env()`.
- `src/darwin/arena/tests_runner.py`:
  - Fix `module_name_from_path(relative_target)`: use `relative_target.removesuffix(".py").replace("/", ".").replace("\\", ".")` (do NOT use `.rstrip(".py")`).
  - Use `validate_module_name(target_module)` from `sandbox.py` at start of `_run_test_gates_async`.
  - Extract a small `_run_holdout_gate(...)` async helper so every function stays <= 8 cognitive complexity; add `require_holdout: bool = False` param to `run_test_gates` (when `require_holdout=True` and holdout file is missing, return failed `TestRunResult`).
- `src/darwin/arena/bench.py`:
  - Validate `corpus_path` using `resolve_safe_path(corpus_path, repo_root)`, validate `target_module` with `validate_module_name`, and raise `ValueError` if `runs <= 0`.
- `src/darwin/arena/sonar.py`:
  - Fix `SonarCloudClient._request`: wrap `HTTPSConnection` in `try ... finally: conn.close()`, raise `RuntimeError` if `resp.status >= 400`.
  - Fix `fetch_quality_gate`: use param `"projectKey"` (NOT `"project"`).
  - Implement `fetch_open_issues(self, branch: str | None = None) -> list[dict[str, object]]` querying `/api/issues/search` with `componentKeys=self.project_key`, `resolved="false"`, optional `branch`. Returns `data.get("issues", [])`.
  - Implement `fetch_measures(self, branch: str | None = None, metric_keys: tuple[str, ...] = ("coverage", "duplicated_lines_density", "cognitive_complexity", "ncloc")) -> dict[str, str]` querying `/api/measures/component` with `component=self.project_key`, `metricKeys=",".join(metric_keys)`, optional `branch`. Returns `{m["metric"]: str(m["value"]) for m in data.get("component", {}).get("measures", []) if "metric" in m and "value" in m}`.
  - In `_run_ruff_async` and `_run_bandit_async`: only return `[]` if stdout is whitespace-empty; if `returncode not in (0, 1)` raise `RuntimeError`.
- `src/darwin/arena/fitness.py`:
  - In `load_baseline(path, allowed_root)`: read with `encoding="utf-8"` and extract known `BaselineMetrics` fields safely (`median_ms`, `total_complexity`, `max_function_complexity`, `ruff_issues`, `bandit_issues`) ignoring extra keys like `throughput_mb_s` or `loc` (so `runs/baseline.json` loads cleanly!).
  - Implement real `_dominates(a: EvaluationResult, b: EvaluationResult) -> bool` and `pareto_front(results: list[EvaluationResult]) -> list[EvaluationResult]`:
    - Helper `_weighted_issues(quality: QualityResult) -> int`: returns `quality.ruff_issues + 3 * quality.bandit_issues + 2 * quality.sonar_issues`.
    - Consider only surviving candidates (`r.alive and r.fitness.gates_passed and r.benchmark is not None and r.complexity is not None and r.quality is not None`).
    - `a` dominates `b` when minimizing `(a.benchmark.median_ms, a.complexity.total_complexity, _weighted_issues(a.quality))`: all `<=` and at least one strictly `<`.
    - `pareto_front` returns non-dominated surviving results sorted descending by `fitness.total`.
- `src/darwin/arena/evaluator.py`:
  - Convert `target_rel_path` via `module_name = module_name_from_path(target_rel_path)` before calling `run_test_gates` and `run_variant_benchmark`.
  - Pass `worktree_root` (NOT `repo_root`) to `judge_variant` so protected file tamper checks verify the worktree itself!
  - Pass `encoding="utf-8"` when reading `source_code_path`.
  - If `not tests.passed`: return `EvaluationResult(..., alive=False, ...)`.
  - Compute real fitness via `compute_fitness(True, bench, cx, quality, baseline, config.fitness)`!
  - Pass `bench_runs` and `fuzz_seed` properly.

## 2. Tests (`tests/test_arena.py` and `tests/test_fitness.py`)
Create thorough unit & integration tests achieving >= 90% branch+line coverage on `src/darwin/arena/`:
- `tests/test_arena.py`:
  - Fix imports (`I001`), test `resolve_safe_path` including sibling prefix bypass attempt (e.g. `root_evil`), `validate_module_name`, `build_restricted_env` (secret stripping), real `run_sandboxed_command` (echo + timeout kill + invalid args).
  - Test `module_name_from_path` (including tricky `"targets/spy.py"` -> `"targets.spy"`), `run_test_gates` (with `monkeypatch` on `run_sandboxed_command`: gate A fail, gate B fail, gate C holdout fail/pass/missing with `require_holdout=True`, valid JSON).
  - Test `run_variant_benchmark` (mocked success, non-zero error, bad JSON, invalid `runs <= 0`).
  - Test `measure_complexity` on `tests/fixtures/toy_parser.py` and empty temp file.
  - Test `run_ruff_check`, `run_bandit_check`, `measure_local_quality` (real clean file + defective file + error branch) and `SonarCloudClient` with fake `HTTPSConnection` (with/without token, `fetch_quality_gate` checking `projectKey`, `fetch_open_issues`, `fetch_measures`, HTTP error status).
  - Test `evaluate_variant` (killed by Predator before tests, failed test gate, full passing run with `monkeypatch` verifying `fitness.total > 0`).
- `tests/test_fitness.py`:
  - Test `load_baseline` on real `runs/baseline.json` (verifying extra fields like `throughput_mb_s` & `loc` don't crash).
  - Test `compute_fitness` (gate fail, faster/simpler/cleaner improvements, zero complexity, negative/zero median).
  - Test `pareto_front` (filtering dead variants, keeping speed/complexity/cleanliness specialists, removing dominated candidates, sorting descending by `fitness.total`).

## 3. Ledger & Verification
- Append session entry (`03d-arena-fix`) to `docs/tirion-ledger.md`.
- Run and verify 0 errors:
  - `ruff check src tests`
  - `bandit -r src`
  - `complexipy src/darwin/arena`
  - `python -m pytest --cov=darwin --cov-branch --cov-report=term-missing`
