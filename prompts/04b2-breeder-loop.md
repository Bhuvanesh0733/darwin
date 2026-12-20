# Phase 4B-2: Fix `breeder.py` & Create `tests/test_breeder_loop.py`

Call `read_slice` on `src/darwin/breeder/breeder.py`, `src/darwin/breeder/__init__.py`, `src/darwin/arena/models.py`, `src/darwin/arena/fitness.py`, and `src/darwin/arena/evaluator.py` first.
Do NOT run `git commit` or `git push`. Do NOT edit `worktree.py` or `tirion_runner.py`.
NEVER use `# NOSONAR`, `# noqa`, `# nosec`, `import subprocess`, or bare `except Exception`.
Keep every function small (`complexipy` <= 10), shallow nesting, clean imports.

## 1. Fix ALL Bugs in `src/darwin/breeder/breeder.py`
Replace the buggy code cleanly:
- Proper imports: `DarwinConfig` from `darwin.config`, `pareto_front` from `darwin.arena.fitness`, `BaselineMetrics, EvaluationResult, FitnessBreakdown` from `darwin.arena.models`, `PredatorVerdict` from `darwin.predator.models`.
- `format_parent_summary(res: EvaluationResult | None, baseline: BaselineMetrics) -> str`:
  - Check `if res is None or res.benchmark is None or res.complexity is None or res.quality is None:` -> format baseline metrics (`median_ms`, `total_complexity`, `max_function_complexity`, `ruff_issues`, `bandit_issues`).
  - Else read metrics from `res.benchmark.median_ms`, `res.complexity.total_complexity`, `res.quality.ruff_issues`, `res.quality.bandit_issues`, `res.fitness.speedup`, and `res.fitness.total` (NOT `res.fitness.median_ms`!).
- `_failed_eval(variant_id: str, reason: str) -> EvaluationResult`:
  - Construct valid `EvaluationResult(variant_id=variant_id, alive=False, predator=PredatorVerdict(False, reason, []), tests=None, benchmark=None, complexity=None, quality=None, fitness=FitnessBreakdown(0.0, 0.0, 0.0, 0.0, 0.0, False))` (6 args on `FitnessBreakdown`, `predator=` not `verdict=`).
- `_run_single_child(...)`:
  - Accept explicit `worktrees_root: Path` (do NOT hardcode `repo_root / "worktrees"`!) and initialize `keep_branch = False` BEFORE `try:` so early failures remove the dead branch!
  - Pass `fuzz_seed` properly (`fuzz_seed + generation` passed from caller).
- `_build_child_spec_and_prompt(...)`:
  - Accept `target_rel_path: str` and `hints: list[str] | None = None`.
  - Pass `baseline_summary = format_parent_summary(None, baseline)` (NOT literal `"Baseline summary"`!) and pass `hints=hints` to `build_mutation_prompt(...)`.
- `run_generation_async(...)` & sync `run_generation(...)`:
  - Accept `target_rel_path: str | None = None` parameter (default `config.target.paths[0]`). Do NOT pass literal `"target_rel_path"`!
  - Copy `current_stats = dict(strategy_stats)` and update per child cleanly before spawning tasks or after results arrive (pass `fuzz_seed + generation` into `_run_single_child`).
  - Call real `pareto = pareto_front(survivors)` (NOT `pareto=[]`!).
  - Implement synchronous wrapper `run_generation(...) -> GenerationOutcome` calling `asyncio.run(run_generation_async(...))`.

## 2. Export Cleanly from `src/darwin/breeder/__init__.py`
Verify `__all__` exports `GenerationOutcome`, `format_parent_summary`, `run_generation`, `run_generation_async`, `update_strategy_stats` (keep `__all__` isort-sorted cleanly for `RUF022`).

## 3. Create `tests/test_breeder_loop.py`
Test `breeder.py` cleanly (>= 95% coverage on `breeder.py`, synchronous tests using `def`, NO `@pytest.mark.asyncio`, sorted imports):
- `test_format_parent_summary_and_update_stats`: verify both `res=None` baseline formatting and real `EvaluationResult` formatting (`benchmark.median_ms`, `complexity.total_complexity`, etc.), plus `update_strategy_stats` immutability & counts.
- `test_run_generation_mixed_outcomes(tmp_path, monkeypatch)`:
  - Config (`load_config()` modified via `replace` cleanly with `population=3, survivors=2, concurrency=2, crossover_count=1`).
  - Setup `wt_root = tmp_path / "wt"`, `repo_root = tmp_path / "repo"`, `artifacts_root = tmp_path / "art"`, `corpus = repo_root / "corpus.json"`, `repo_root.mkdir()`, `corpus.write_text("{}")`.
  - Seed pool of 2 surviving `EvaluationResult`s + `parent_branches={"p1": "evo/r/p1", "p2": "evo/r/p2"}`.
  - Monkeypatch `ensure_worktree_async`, `read_branch_file_async` (returns `"def f(): pass"`), `run_tirion_mutation_async`, `list_changed_files_async` (returns `["targets/tangled_json.py"]`), `commit_worktree_changes_async`, `remove_worktree_async` (record `keep_branch` args!), and `evaluate_variant`:
    - Child 0 (crossover): Tirion succeeds, `evaluate_variant` survives (`alive=True, gates_passed=True, fitness=0.88`). Verify `commit_worktree_changes_async` called and `keep_branch=True` and `parent_branches` updated.
    - Child 1: Tirion fails (`success=False, error="timeout"`). Verify dead `EvaluationResult`, `evaluate_variant` NOT called for child 1, `keep_branch=False`.
    - Child 2: Tirion succeeds, `evaluate_variant` kills (`alive=False, gates_passed=False`). Verify `commit_worktree_changes_async` NOT called for child 2 and `keep_branch=False`.
  - Assert `len(outcome.breed_results) == 3`, `len(outcome.survivors) == 1`, `outcome.champion.variant_id == outcome.survivors[0].variant_id`, `outcome.pareto` contains champion, and `sum(s.attempts for s in outcome.strategy_stats.values()) == 3`.

## 4. Verify
Run `ruff check --fix src/darwin/breeder tests/test_breeder_loop.py tests/test_breeder_core.py` then `ruff check src/darwin/breeder tests/test_breeder_loop.py tests/test_breeder_core.py && bandit -r src && complexipy src/darwin/breeder && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing tests/test_breeder_loop.py tests/test_breeder_core.py`.
