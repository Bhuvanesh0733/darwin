# Tiny CI Fix: Mock `find_tirion_executable` in `tests/test_breeder_runner.py`

GitHub Actions (`ubuntu-latest`) does not have `tirion` installed locally, so `test_run_tirion_mutation_async` and `test_check_vortex_status` fail on Ubuntu unless `darwin.breeder.tirion_runner.find_tirion_executable` is mocked.

Call `read_slice` first on `tests/test_breeder_runner.py` lines 125-168 and `docs/tirion-ledger.md`. Do NOT edit `src/` and do NOT run `git commit`.

1. In `tests/test_breeder_runner.py`:
   - In `test_run_tirion_mutation_async(tmp_path)`: patch `darwin.breeder.tirion_runner.find_tirion_executable` returning `Path("/usr/bin/tirion")` in BOTH `run_retry_test` and `run_exhausted_test`.
   - In `test_check_vortex_status`: patch `darwin.breeder.tirion_runner.find_tirion_executable` returning `Path("/usr/bin/tirion")`, AND add assertion that when `find_tirion_executable` raises `FileNotFoundError`, `check_vortex_status(Path(".")) is None`.
   - Also check `test_find_git_executable` / other tests have zero OS assumptions.
2. Append `04c-fix-runner-ci-mock` cleanly to `docs/tirion-ledger.md`.
3. Verify `ruff check src tests && bandit -r src && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` passes completely (exit 0).
