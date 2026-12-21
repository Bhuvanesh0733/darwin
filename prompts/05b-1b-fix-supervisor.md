# Fix `src/darwin/orchestrator/supervisor.py` & `tests/test_supervisor.py`

Read ONLY `src/darwin/orchestrator/supervisor.py`, `src/darwin/breeder/models.py`, and `tests/test_supervisor.py` via `read_slice`.
NEVER run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`, or bare `except Exception`.

## 1. Fixes in `src/darwin/orchestrator/supervisor.py`
1. At line ~230 where `BreedResult(...)` is constructed: pass ALL required fields matching `BreedResult` in `src/darwin/breeder/models.py` (`spec=spec, success=eval_res.alive, session_id="", duration_s=0.0, input_tokens=0, output_tokens=0, cost_usd=0.0, changed_files=[], error=None if eval_res.alive else (eval_res.predator.reason if eval_res.predator else "Failed")`).
2. Extract clean tiny helper `_default_parent_evals(fitness: float = 0.5) -> list[EvaluationResult]` returning `[EvaluationResult(variant_id="ancestor", alive=True, predator=PredatorVerdict(True, "", []), tests=None, benchmark=None, complexity=None, quality=None, fitness=FitnessBreakdown(fitness, 0.0, 0.0, 0.0, 1.0, True))]`.
   - In `run_evolution_loop`: initialize `parent_evals = _default_parent_evals(best_fitness)` (so `plan_generation_specs` -> `select_parents` NEVER receives empty `survivors=[]` on generation 1 or interrupted resume!). If a generation produces no survivors (`not outcome.survivors`), keep the previous non-empty `parent_evals` rather than setting `[]`!
3. Remove the dead leftover placeholder loops around lines 382–391 (`for s in outcome.survivors: pass` and `for res, eval_res, branch in []: pass`), keeping ONLY the real `parent_branches` update (`for s in outcome.survivors: if s.variant_id in state.children: parent_branches[s.variant_id] = state.children[s.variant_id].branch_name`) and keep `complexipy <= 10` on every function (split `_init_or_resume_loop` cleanly if `run_evolution_loop` exceeds complexity 10).
4. In `reconcile_interrupted_run` & `_specs_for_run`: verify `state.stage` resets cleanly when resuming and clean out dead/unreachable lines if any.

## 2. Fixes & Full Coverage in `tests/test_supervisor.py`
1. Replace `class DummyConfig` mutable class attributes (`paths = [...]`) with a clean dataclass / `__init__` (`ruff` `RUF012` clean!).
2. In `test_run_supervised_generation_fresh_and_resume`: after the first fresh run finishes (`c00` and `c01` judged), set `c01` back to `stage="PLANNED"` (`state_resumed = advance_child_stage(state, replace(state.children["g01-c01"], stage="PLANNED"))`) BEFORE calling `run_supervised_generation(..., existing_state=state_resumed)` so it tests skipping `c00` and executing ONLY `c01`!
3. Expand `test_run_evolution_loop_scenarios` (with `allowed_runs_root=tmp_path`) to test:
   - Multi-generation (`max_generations=2`) fresh run with plateau reset/increment + `COMPLETED` final stage
   - Interrupted mid-gen-1 `state.json` resume via `run_evolution_loop` (verifying `"process stopped"` + `"picked up again..."` + gen 2 completion!)
   - Zero budget (`time_budget_hours=0.0`) stopping cleanly at `COMPLETED`
   - Already-`COMPLETED` early return!
   - Error path when `run_single_child_async` isn't skipped or `reconcile_interrupted_run` `OSError` cleanup handling + `allowed_runs_root` path validation error (`ValueError`).

## 3. Verification (MUST ALL EXIT 0)
Run:
`ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin.orchestrator.supervisor --cov-branch --cov-report=term-missing --cov-fail-under=90 tests/test_supervisor.py tests/test_breeder_loop.py`
