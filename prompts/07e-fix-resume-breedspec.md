# Phase 7E: Fix `_reconstruct_pending_specs` to Return `BreedSpec` & Enrich `generation completed`

NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

Read `src/darwin/orchestrator/supervisor.py` around `_reconstruct_pending_specs` and `_finalize_generation` via `read_slice`.
1. Import `BreedSpec` from `darwin.breeder.models` and change `_reconstruct_pending_specs(...)` to return real `list[BreedSpec]` instances (NOT dicts!) with `variant_id`, `generation`, `child_index`, `strategy`, `parent_ids=(parent_branch,)`, `parent_branch=parent_branch`, `branch_name=child.branch_name`, `worktree_path=worktrees_root / existing_state.run_id / vid`.
   - Pick `parent_branch = next((b for k, b in existing_state.parent_branches.items() if k != base_branch), base_branch)` (or `base_branch` if empty) so resumed Generation 2 children inherit from Generation 1 survivors cleanly!
2. In `_finalize_generation(...)`: make sure the `"generation completed"` event payload includes:
   `{"generation": state.generation, "champion_id": state.champion_id, "best_fitness": round(state.best_fitness, 6), "best_speedup": round(champion.fitness.speedup, 4) if champion else 1.0, "survivor_count": len(survivors), "killed_count": len(evaluations) - len(survivors)}`.
3. Update `tests/test_supervisor.py` ONLY if needed so the resume test asserts reconstructed specs are `BreedSpec` instances (with `.is_crossover` attribute!).
4. Verify `ruff check src tests && complexipy src/darwin/orchestrator/supervisor.py && python -m pytest -p no:asyncio tests/test_supervisor.py` all exit 0!
