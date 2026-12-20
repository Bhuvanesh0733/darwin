# Phase 4D: Fix Duplicate Test in `test_breeder_runner.py` & Harden Live Breeder Prompt/Env

Call `read_slice` on `tests/test_breeder_runner.py`, `src/darwin/breeder/tirion_runner.py`, `src/darwin/breeder/strategies.py`, and `docs/tirion-ledger.md` first.
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

1. **Fix CI bug in `tests/test_breeder_runner.py`**:
   - Delete the duplicated second `# Exhausted retries test` block (lines 169-181) that lacked `mock_find` (`find_tirion_executable` patch), which caused Ubuntu CI to fail with `FileNotFoundError`.
   - Adjust `test_run_tirion_mutation_async` if needed so `TirionConfig(max_retries=1)` and `timeout_s` work cleanly.
2. **Harden `src/darwin/breeder/tirion_runner.py`**:
   - Raise `TirionConfig.max_model_requests` default from `12` to `20`.
   - In `build_tirion_env`: prepend `str(Path(sys.executable).parent)` and `str(Path(sys.executable).parent / "Scripts")` onto `PATH` (using `os.pathsep`) so Tirion shell tools always find the active `python` / `pytest` / `ruff` executables! Also allow optional `DARWIN_TARGET_MODULE` if present or set via `extra_env`.
   - In `parse_result_json`: also extract `"reason": outcome.get("reason")`.
   - In `run_tirion_mutation_async`: set `error_text = str(parsed.get("error") or parsed.get("reason") or res.stderr or f"exit {res.returncode}")` cleanly so `BreedResult.error` never prints `"Tirion failed: None"`.
3. **Harden `src/darwin/breeder/strategies.py` prompts**:
   - In `build_mutation_prompt` and `build_crossover_prompt`: tell Tirion:
     - Call `read_slice` once on the full `target_rel_path`, then rewrite cleanly with `write_file` (do NOT waste turns on indented `apply_patch` mismatches).
     - Validate ONLY with `arena_fixtures/public_tests/test_oracle.py` using `"{sys.executable}"` (pass `DARWIN_TARGET_MODULE=<module_name_from_target>` inline if needed, e.g. PowerShell `$env:DARWIN_TARGET_MODULE=...; & "<exe>" -m pytest -q arena_fixtures/public_tests/test_oracle.py`). Do NOT run `pytest tests/`.
   - Keep `complexipy` <= 10 for every modified function.
4. **Update `docs/tirion-ledger.md`** (`04d-fix-live-breeder-and-ci`) and run:
   `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`.
