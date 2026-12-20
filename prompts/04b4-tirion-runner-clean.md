# Tiny Refactor: Lower `tirion_runner.py` Complexity & Test Retry Paths

Call `read_slice` on `src/darwin/breeder/tirion_runner.py` and `tests/test_breeder_runner.py` first.
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

1. In `src/darwin/breeder/tirion_runner.py`:
   - Extract `_build_tirion_args(exe: Path, spec: BreedSpec, tirion_cfg: TirionConfig, prompt_file: Path, res_file: Path) -> list[str]` (complexity 0).
   - Extract `_safe_parse_result(res_file: Path, artifacts_root: Path) -> dict[str, object]` wrapping `parse_result_json(...)` cleanly on `(FileNotFoundError, json.JSONDecodeError)` returning `{}`.
   - Simplify `run_tirion_mutation_async` using those helpers so EVERY function in `src/darwin/breeder/tirion_runner.py` has `complexipy` <= 10!
2. In `tests/test_breeder_runner.py`:
   - Add tests for `run_tirion_mutation_async` retry on `"429"` then success (with async noop `sleep_fn`), exhausted retries returning `BreedResult(success=False, ...)`, missing/bad result file still completing cleanly, sync `run_tirion_mutation`, and `check_vortex_status` non-zero + `FileNotFoundError` returning `None` (pushing `tirion_runner.py` coverage >= 90%).
3. Append `04b4-tirion-runner-clean` to `docs/tirion-ledger.md`.
4. Verify `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` ALL pass cleanly with exit 0.
