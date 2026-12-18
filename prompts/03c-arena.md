# Phase 3B: Implement Darwin Arena & Fitness Engine

Implement the deterministic evaluation engine in `src/darwin/arena/` and comprehensive tests in `tests/test_arena.py` and `tests/test_fitness.py`.

## Hard Rules & Standards
- Python 3.14+, small single-purpose functions, shallow nesting (keep every function under complexipy limit <= 12), zero duplicated logic.
- NEVER use `# NOSONAR`, `# noqa`, `# nosec`, or Sonar exclusions.
- NEVER import `subprocess` (triggers Bandit B404/B603). Use `asyncio.create_subprocess_exec` with explicit `asyncio.wait_for` timeout and process termination (`proc.kill()` + `await proc.wait()`).
- NEVER use `urllib.request.urlopen` (triggers Bandit B310). Use `http.client.HTTPSConnection` with explicit timeout for SonarCloud HTTPS API calls.
- Prevent path traversal (Sonar S8707): add a shared helper `resolve_safe_path(path: Path, allowed_root: Path) -> Path` in `src/darwin/arena/sandbox.py` and validate all workspace/corpus/target paths against their `allowed_root` before I/O or process launch.
- Reuse `darwin.config` (`DarwinConfig`, `FitnessConfig`, `TargetConfig`) and `darwin.predator` (`PredatorVerdict`, `judge_variant`, `compute_tree_hashes`).
- Do NOT modify `arena_fixtures/`.
- Do NOT run `git commit` or `git push`. Only edit source/test/doc files and verify all checks.

## Files to Create
1. `src/darwin/arena/__init__.py` — Export key models & runner (`EvaluationResult`, `evaluate_variant`, `compute_fitness`, `pareto_front`).
2. `src/darwin/arena/models.py` — Clean dataclasses:
   - `CommandResult(returncode: int, stdout: str, stderr: str, timed_out: bool, duration_ms: float)`
   - `TestRunResult(passed: bool, public_passed: bool, fuzz_passed: bool, holdout_passed: bool, holdout_counts: dict[str, int], details: str)`
   - `BenchmarkResult(median_ms: float, min_ms: float, max_ms: float, throughput_mb_s: float, raw: dict[str, float])`
   - `ComplexityResult(total_complexity: int, max_function_complexity: int, loc: int, functions: dict[str, int])`
   - `QualityResult(ruff_issues: int, bandit_issues: int, sonar_issues: int, quality_gate_ok: bool | None, source: str, raw_issues: list[dict[str, object]])`
   - `BaselineMetrics(median_ms: float, total_complexity: int, max_function_complexity: int, ruff_issues: int = 1, bandit_issues: int = 0)`
   - `FitnessBreakdown(total: float, speed_score: float, complexity_score: float, sonar_score: float, speedup: float, gates_passed: bool)`
   - `EvaluationResult(variant_id: str, alive: bool, predator: PredatorVerdict, tests: TestRunResult | None, benchmark: BenchmarkResult | None, complexity: ComplexityResult | None, quality: QualityResult | None, fitness: FitnessBreakdown)`
3. `src/darwin/arena/sandbox.py`:
   - `SAFE_ENV_KEYS = ("SYSTEMROOT", "COMSPEC", "WINDIR", "TEMP", "TMP", "PATH")`
   - `resolve_safe_path(path: Path, allowed_root: Path) -> Path`: resolves both and raises `ValueError` if not relative to `allowed_root`.
   - `build_restricted_env(extra_env: dict[str, str] | None = None, pythonpath_entries: list[Path] | None = None) -> dict[str, str]`: copies ONLY safe OS runtime keys from `os.environ` (never leaking secrets like `OPENAI_API_KEY`, `SONAR_TOKEN`, `GITHUB_TOKEN`, etc.), applies `PYTHONPATH` cleanly if provided, and applies `extra_env`.
   - `run_sandboxed_command(args: list[str], cwd: Path, allowed_root: Path, timeout_s: float = 60.0, env: dict[str, str] | None = None) -> CommandResult`: validates `cwd` with `resolve_safe_path`, requires non-empty `args` where executable exists or equals `sys.executable`, executes via `asyncio.create_subprocess_exec(*args, cwd=str(safe_cwd), env=env or build_restricted_env())`, enforces `timeout_s` via `asyncio.wait_for`, kills process cleanly on timeout, measures elapsed `duration_ms` with `time.perf_counter()`, returns `CommandResult`.
4. `src/darwin/arena/tests_runner.py`:
   - `module_name_from_path(relative_target: str) -> str` (e.g. `"targets/tangled_json.py"` -> `"targets.tangled_json"`).
   - `run_test_gates(worktree_root: Path, repo_root: Path, target_module: str, fuzz_seed: int, allow_holdout: bool = True, timeout_s: float = 60.0) -> TestRunResult`:
     - Builds isolated `env` with `PYTHONPATH` placing `worktree_root` first and `repo_root` second, `DARWIN_TARGET_MODULE=target_module`, `DARWIN_FUZZ_SEED=str(fuzz_seed)`.
     - Gate A: runs `[sys.executable, "-m", "pytest", "arena_fixtures/public_tests/test_oracle.py", "-q"]` with `cwd=repo_root` (`public_passed`).
     - Gate B (only if Gate A passes): runs `[sys.executable, "-m", "pytest", "arena_fixtures/public_tests/test_differential.py", "-q"]` with `cwd=repo_root` (`fuzz_passed`).
     - Gate C (only if Gate A and Gate B pass, `allow_holdout` is True, and `(repo_root / ".holdout" / "holdout_corpus.json").exists()`): runs `[sys.executable, "-c", "import json, sys; from scripts.generate_holdout import run_holdout; print(json.dumps(run_holdout(sys.argv[1])))", target_module]` after verifying `target_module` matches `^[A-Za-z_][A-Za-z0-9_.]*$`. Parses JSON `{"passed": int, "failed": int}` and checks `failed == 0 and passed > 0`.
     - If `.holdout/holdout_corpus.json` does not exist when `allow_holdout=True`, keep `holdout_passed=True` when `allow_holdout` isn't strictly required OR expose `require_holdout: bool = False` so dry unit tests work cleanly while real Arena sets `require_holdout=True`.
5. `src/darwin/arena/bench.py`:
   - `run_variant_benchmark(worktree_root: Path, repo_root: Path, corpus_path: Path, target_module: str, runs: int = 5, timeout_s: float = 120.0) -> BenchmarkResult`:
     - Validates paths (`corpus_path` under `repo_root`, `target_module` identifier regex), launches `[sys.executable, "-m", "arena_fixtures.bench.bench_runner", "--target", target_module, "--corpus", str(safe_corpus), "--runs", str(runs)]` with restricted `env` (`PYTHONPATH` = `worktree_root` then `repo_root`). Parses stdout JSON (`median_ms`, `min_ms`, `max_ms`, `throughput_mb_s`) and returns `BenchmarkResult`. Raises clear `RuntimeError` if non-zero exit or invalid JSON.
6. `src/darwin/arena/complexity.py`:
   - `measure_complexity(file_path: Path, allowed_root: Path) -> ComplexityResult`:
     - Validates `file_path` via `resolve_safe_path`.
     - Counts non-empty LOC (`len(source.splitlines())`), and calls `complexipy.file_complexity(str(safe_path))` (extracting `total_complexity = res.complexity`, `functions = {f.name: f.complexity for f in res.functions}`, `max_function_complexity = max(functions.values(), default=0)`).
7. `src/darwin/arena/sonar.py`:
   - Local fast quality analysis for variants:
     - `run_ruff_check(target_path: Path, allowed_root: Path) -> list[dict[str, object]]`: runs `[sys.executable, "-m", "ruff", "check", str(safe_path), "--output-format", "json"]`, parses stdout JSON array safely.
     - `run_bandit_check(target_path: Path, allowed_root: Path) -> list[dict[str, object]]`: runs `[sys.executable, "-m", "bandit", "-f", "json", str(safe_path)]`, parses `stdout` JSON `results` list safely.
     - `measure_local_quality(target_path: Path, allowed_root: Path) -> QualityResult`: combines ruff + bandit issue counts cleanly (`source="local"`).
   - Authoritative SonarQube Cloud REST client (`SonarCloudClient`):
     - Uses `http.client.HTTPSConnection("sonarcloud.io", timeout=timeout_s)`.
     - Supports `project_key: str` (default `"Bhuvanesh0733_darwin"`) and optional `token: str | None` (`Bearer` header only when provided; never stores tokens).
     - `fetch_quality_gate(branch: str | None = None) -> dict[str, object]` (`/api/qualitygates/project_status`)
     - `fetch_open_issues(branch: str | None = None) -> list[dict[str, object]]` (`/api/issues/search`)
     - `fetch_measures(branch: str | None = None, metric_keys: tuple[str, ...] = ("coverage", "duplicated_lines_density", "cognitive_complexity", "ncloc")) -> dict[str, str]` (`/api/measures/component`)
     - Use `urllib.parse.urlencode` safely for query strings (and only path + query on fixed host `"sonarcloud.io"`).
8. `src/darwin/arena/fitness.py`:
   - `load_baseline(path: Path, allowed_root: Path) -> BaselineMetrics`: reads baseline JSON safely (`resolve_safe_path`).
   - `compute_fitness(gates_passed: bool, benchmark: BenchmarkResult | None, complexity: ComplexityResult | None, quality: QualityResult | None, baseline: BaselineMetrics, weights: FitnessConfig) -> FitnessBreakdown`:
     - If not `gates_passed` or `benchmark is None` or `complexity is None` or `quality is None` or `benchmark.median_ms <= 0`: return zeroed `FitnessBreakdown(..., gates_passed=False)`.
     - `speedup = baseline.median_ms / benchmark.median_ms`
     - `speed_score = baseline.median_ms / (baseline.median_ms + benchmark.median_ms)`
     - `eff_cx = 0.6 * complexity.total_complexity + 0.4 * complexity.max_function_complexity`
     - `base_cx = max(1.0, 0.6 * baseline.total_complexity + 0.4 * baseline.max_function_complexity)`
     - `complexity_score = 1.0 if eff_cx <= 0 else base_cx / (base_cx + eff_cx)`
     - `weighted_issues = quality.ruff_issues + 3 * quality.bandit_issues + 2 * quality.sonar_issues`
     - `sonar_score = 1.0 / (1.0 + 0.25 * max(0, weighted_issues))`
     - `total = round(weights.speed_weight * speed_score + weights.complexity_weight * complexity_score + weights.sonar_weight * sonar_score, 6)`
   - `pareto_front(results: list[EvaluationResult]) -> list[EvaluationResult]`: returns non-dominated alive/passing results minimizing `(benchmark.median_ms, complexity.total_complexity, weighted_issues)` with clean helper `_dominates(a, b) -> bool`.
9. `src/darwin/arena/evaluator.py` (orchestrates full Arena + Predator evaluation of a single variant):
   - `evaluate_variant(variant_id: str, worktree_root: Path, repo_root: Path, target_rel_path: str, corpus_path: Path, baseline: BaselineMetrics, config: DarwinConfig, changed_files: list[str] | None = None, expected_hashes: dict[str, str] | None = None, fuzz_seed: int = 1337, bench_runs: int = 5, allow_holdout: bool = True) -> EvaluationResult`:
     1. Read target source code from `resolve_safe_path(worktree_root / target_rel_path, worktree_root)`.
     2. Run `judge_variant(source_code, changed_files or [], [target_rel_path], expected_hashes, repo_root)`. If not `alive`, immediately return dead `EvaluationResult` without executing untrusted variant code.
     3. Run `run_test_gates(...)`. If `not tests.passed`, return dead `EvaluationResult`.
     4. Run `run_variant_benchmark(...)`, `measure_complexity(...)`, `measure_local_quality(...)`.
     5. Compute `compute_fitness(...)` and return `EvaluationResult`.

## Verification Tests (`tests/test_arena.py`, `tests/test_fitness.py`)
- Test `resolve_safe_path` traversal rejection (`../`), `build_restricted_env` secret stripping, `run_sandboxed_command` real quick python execution & timeout termination.
- Test `measure_complexity` on `tests/fixtures/toy_parser.py` and temporary python files.
- Test `run_ruff_check`, `run_bandit_check`, `measure_local_quality` on clean and defective files.
- Test `SonarCloudClient` with mocked `http.client.HTTPSConnection` verifying headers (with/without token), query encoding, and response parsing (quality gate, issues, measures).
- Test `run_test_gates` and `run_variant_benchmark` (with clean mocked `run_sandboxed_command` plus module name validation rejecting unsafe module strings).
- Test `compute_fitness`, `load_baseline`, and `pareto_front` edge cases (gate failure, faster/simpler/cleaner dominance, ties).
- Test `evaluate_variant` end-to-end with mocked test/bench runners killing a Predator-flagged variant before running tests, failing a test-failing variant, and scoring a healthy faster variant above baseline.
- Maintain >= 90% branch+line coverage across `src/darwin/arena/`.

## Ledger
- Append one concise row/entry for this session (`03c-arena`) to `docs/tirion-ledger.md`.

## Final Checks to Run Before Finishing
- `ruff check src tests`
- `bandit -r src`
- `complexipy src/darwin/arena`
- `python -m pytest --cov=darwin --cov-branch --cov-report=term-missing`
