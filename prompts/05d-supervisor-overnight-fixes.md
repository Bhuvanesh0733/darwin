# Phase 5D: Fix 4 Real-Run Bugs & Rich Telemetry in `supervisor.py` / `breeder.py`

Read `src/darwin/orchestrator/supervisor.py` and `src/darwin/breeder/breeder.py` (lines 300–333) via `read_slice`.
NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`, or bare `except Exception`. Keep ALL functions `complexipy <= 10`.

## Exact Fixes
1. **`src/darwin/orchestrator/supervisor.py` (`_run_single_child_eval`)**:
   - Accept and pass real `baseline` (NOT `baseline=None`!) and `bench_runs: int = 3` into `run_single_child_async(...)`.
   - Pass `state.base_branch` (NOT hardcoded `"ancestor"`) in `run_supervised_generation(..., base_branch: str = "ancestor")`.
2. **`src/darwin/orchestrator/supervisor.py` (`_run_pending_children` & `_finalize_generation`)**:
   - In `_run_pending_children`, emit rich `"child judged"` payload:
     ```python
     payload = {
         "generation": state.generation,
         "variant_id": vid,
         "parent_ids": list(_spec_attr(spec, "parent_ids")) if hasattr(spec, "parent_ids") or (isinstance(spec, dict) and "parent_ids" in spec) else [state.base_branch],
         "strategy": strategy,
         "branch_name": branch_name,
         "alive": eval_res.alive,
         "killed_reason": (eval_res.predator.cause_of_death or "") if eval_res.predator and not eval_res.alive else "",
         "cheating_flags": [f"{f.detector}: {f.message}" for f in eval_res.predator.flags] if eval_res.predator else [],
         "fitness": round(eval_res.fitness.total, 6),
         "median_ms": round(eval_res.benchmark.median_ms, 2) if eval_res.benchmark else 0.0,
         "throughput_mb_s": round(eval_res.benchmark.throughput_mb_s, 4) if eval_res.benchmark else 0.0,
         "speedup": round(eval_res.fitness.speedup, 4),
         "complexity": eval_res.complexity.total_complexity if eval_res.complexity else 0,
         "max_complexity": eval_res.complexity.max_function_complexity if eval_res.complexity else 0,
     }
     ```
     (Note: `PredatorVerdict` fields in `src/darwin/predator/models.py` are `alive`, `cause_of_death`, and `flags: list[CheatFlag]`. Convert `CheatFlag` objects to strings cleanly as shown above so `json.dumps` always succeeds!)
   - In `_finalize_generation`, emit rich `"generation completed"` payload:
     `{"generation": state.generation, "champion_id": state.champion_id, "best_fitness": round(state.best_fitness, 6), "best_speedup": round(champion.fitness.speedup, 4) if champion else 1.0, "survivor_count": len(survivors), "killed_count": len(evaluations) - len(survivors)}`.
3. **`src/darwin/orchestrator/supervisor.py` (`_init_loop_state` & `run_evolution_loop`)**:
   - In `_init_loop_state`, when `existing_state` is reconciled and `not next_pending_children(existing_state)`, advance `start_gen = existing_state.generation + 1` (and set `gen_existing = None`).
   - Add crisp helper `_reconstruct_pending_specs(existing_state: RunState, worktrees_root: Path, base_branch: str) -> list[BreedSpec]` so resuming a generation with pending children actually re-runs those pending children (`BreedSpec(variant_id=vid, generation=existing_state.generation, child_index=..., strategy=child.strategy, parent_ids=(base_branch,), parent_branch=base_branch, branch_name=child.branch_name, worktree_path=worktrees_root / existing_state.run_id / vid)`) instead of passing `specs = []`!
4. **`src/darwin/breeder/breeder.py` (`run_single_child_async`)**:
   - Note in `_run_single_child`: pass `expected_hashes` cleanly if provided and pass real `format_parent_summary(None, baseline)` into `build_mutation_prompt` / `build_crossover_prompt` (instead of dummy `"Parent A"` string when `parent_summary` is missing!).
   - Also keep `bench_runs` default compatible (`bench_runs: int = 3` in `supervisor.py` calls).
5. **Verify `tests/test_supervisor.py`**:
   - Assert `"child judged"` event contains `alive`, `fitness`, `speedup`, `strategy`, `branch_name` and `"generation completed"` contains `champion_id`, `best_speedup`, `survivor_count`.
   - Assert interrupted gen-1 resume actually executes pending child `g01-c01` (not skipped!).
6. **`orchestrator/orchestrator.test.mjs` line 54**:
   - Change `assert.equal(effectLines.filter(l => l.includes("step\":\"finalize")).length, 1);` to `assert.equal(effectLines.filter(l => l.includes("step\":\"finalize")).length, 2);` (with a crisp 1-line comment: `plan` and `run` were checkpointed and skipped on resume; interrupted `finalize` re-runs on resume).
   - Run `node --test orchestrator/orchestrator.test.mjs` and verify `pass 3, fail 0`!
7. **Ledger**:
   - Append concise entries for `05c-omega-node` and `05d-supervisor-overnight-fixes` to `docs/tirion-ledger.md`.
8. Run ALL 5 gates and confirm exit 0:
   `node --test orchestrator/orchestrator.test.mjs && ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`
