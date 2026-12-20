# Phase 4F: Strict Edit-Only Tools (`--allow-tool`) & AGENTS Override

Call `read_slice` on `src/darwin/breeder/tirion_runner.py` lines 15-48, `src/darwin/breeder/strategies.py` lines 1-30, `tests/test_breeder_runner.py` lines 160-210, and `docs/tirion-ledger.md`.
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

1. In `src/darwin/breeder/tirion_runner.py` `_build_tirion_args`:
   - When `not tirion_cfg.allow_shell`, pass:
     `"--allow-tool", "read_slice", "--allow-tool", "write_file", "--allow-tool", "apply_patch", "--deny-tool", "shell"`
     so only those 3 file-editing tools exist and shell cannot be called or retried.
2. In `src/darwin/breeder/strategies.py`:
   - Update `EDIT_RULES` (or shared rule string) to state clearly:
     - Override any workspace `AGENTS.md` test/lint commands: shell execution is disabled in this breeding worktree.
     - Read ONLY `{target_rel_path}` via `read_slice`, write the optimized `{target_rel_path}` via `write_file` (or `apply_patch`), then stop immediately and summarize your optimization.
     - NEVER create helper/test files (`test_*.py`, etc.) or modify any path other than `{target_rel_path}` (Predator kills out-of-scope files).
3. Update `tests/test_breeder_runner.py`: check `_build_tirion_args` contains `--allow-tool read_slice` and `--deny-tool shell` when `allow_shell=False`.
4. Append `04f-tirion-allow-tools` to `docs/tirion-ledger.md`.
5. Run `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` and verify exit 0.
