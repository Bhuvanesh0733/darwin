# Focused Task: Complete `tests/test_fitness.py` and Create `tests/test_evaluator.py`

Write ONLY `tests/test_fitness.py` and `tests/test_evaluator.py`. Do NOT read unrelated files, do NOT edit `src/`, and do NOT run `git commit`. Never use `# NOSONAR`, `# noqa`, `# nosec`.

## 1. Overwrite `tests/test_fitness.py`
Use `from darwin.config import FitnessConfig`, `from darwin.arena.fitness import compute_fitness, load_baseline, pareto_front`, and `from darwin.arena.models import BaselineMetrics, BenchmarkResult, ComplexityResult, EvaluationResult, FitnessBreakdown, QualityResult`.
Include these 3 test functions:
1. `test_load_baseline_real_and_tmp(tmp_path)`:
   - Load real `Path("runs/baseline.json")` with `allowed_root=Path(".")`, assert `median_ms > 0`.
   - Write temp JSON with extra `throughput_mb_s` and `loc` keys, load and verify fields match.
2. `test_compute_fitness_all_branches()`:
   - `gates_passed=False`, `benchmark=None`, `complexity=None`, `quality=None`, `median_ms=0.0` each return `gates_passed=False, total=0.0`.
   - Zero complexity (`total_complexity=0, max_function_complexity=0`), zero issues (`0,0,0`), `median_ms=25.0`, `baseline=BaselineMetrics(100.0, 20, 10, 1, 0)`, `FitnessConfig(0.5, 0.3, 0.2)` -> `speedup == 4.0`, `speed_score == 0.8`, `complexity_score == 1.0`, `sonar_score == 1.0`, `total == 0.9`.
   - Non-zero complexity (`20, 10`) & issues (`ruff=1, bandit=1, sonar=1`) -> `complexity_score == 0.5`, `sonar_score == 1.0 / 2.5`.
3. `test_pareto_front_filtering_and_sorting()`:
   - Build a helper `_result(vid, alive, gates, ms, cx, ruff, total)` using `PredatorVerdict(True, None, [])` from `darwin.predator.models`.
   - Pass list containing:
     - dead variant (`alive=False`), failed-gate variant (`gates=False`),
     - speed specialist (`10, 30, 2, 0.75`),
     - quality specialist (`20, 20, 0, 0.85`),
     - balanced (`15, 15, 1, 0.80`),
     - dominated (`30, 40, 5, 0.40`).
   - Assert dead, failed-gate, and dominated are excluded; 3 specialists remain; `variant_id` order is `["quality", "balanced", "speed"]`.

## 2. Create `tests/test_evaluator.py`
Test `evaluate_variant` (`src/darwin/arena/evaluator.py`) and synchronous `run_test_gates` / `_run_holdout_gate` (`src/darwin/arena/tests_runner.py`):
1. `test_evaluate_variant_predator_test_fail_and_pass(tmp_path, monkeypatch)`:
   - Setup `wt = tmp_path / "wt"`, `(wt / "targets").mkdir(parents=True)`, `repo = tmp_path / "repo"`, `repo.mkdir()`, `corpus = repo / "c.json"`, `corpus.write_text("{}")`, `target = wt / "targets" / "toy.py"`, `baseline = BaselineMetrics(100.0, 20, 10, 1, 0)`, `cfg = load_config()`.
   - Case A (Predator kills): write `"import json\ndef parse(s):\n    return json.loads(s)\n"` to `target`. Call `evaluate_variant("v1", wt, repo, "targets/toy.py", corpus, baseline, cfg)` -> `alive is False, predator.alive is False, tests is None`.
   - Case B (Test fail): write `"def parse(s: str) -> str:\n    return s\n"` to `target`. Monkeypatch `darwin.arena.evaluator.run_test_gates` returning `TestRunResult(False, False, False, False, {}, "fail")`. Assert `alive is False, predator.alive is True, fitness.gates_passed is False`.
   - Case C (All pass): Keep clean `target`, monkeypatch `darwin.arena.evaluator.run_test_gates` returning `TestRunResult(True, True, True, True, {}, "ok")` and `darwin.arena.evaluator.run_variant_benchmark` returning `BenchmarkResult(25.0, 20.0, 30.0, 2.0, {})` (let real `measure_complexity` & `measure_local_quality` execute). Assert `alive is True, fitness.gates_passed is True, fitness.speedup == 4.0, fitness.total > 0.7`.
2. `test_run_test_gates_sync_and_holdout_branches(tmp_path, monkeypatch)`:
   - Monkeypatch `darwin.arena.tests_runner.run_sandboxed_command` (`AsyncMock`):
     - Missing holdout with `require_holdout=False` -> `passed is True, holdout_passed is True`.
     - Create `(tmp_path / ".holdout" / "holdout_corpus.json")`:
       - Pass `'{"passed": 57, "failed": 0}'` -> `passed is True, holdout_counts == {"passed": 57, "failed": 0}`.
       - Fail `'{"passed": 56, "failed": 1}'` -> `passed is False, holdout_passed is False`.
       - Non-zero returncode on 3rd call -> `passed is False, holdout_passed is False`.
       - Invalid JSON `'bad-json'` on 3rd call -> `passed is False, holdout_passed is False`.

## 3. Verify
Run `ruff check tests/test_fitness.py tests/test_evaluator.py && python -m pytest tests/test_fitness.py tests/test_evaluator.py` cleanly once.
