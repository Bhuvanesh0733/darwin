# Quick CI Fix: Replace `@pytest.mark.asyncio` with `asyncio.run()`

GitHub Actions CI (`ubuntu-latest`) installs only `pyproject.toml` dependencies (`pytest-asyncio` is not included), so `@pytest.mark.asyncio` fails in CI. Convert the 3 async test functions to standard `def` functions using `asyncio.run(...)`, and make `tests/test_sandbox.py` use `tmp_path`.

Do NOT edit `src/` and do NOT run `git commit`. Call `read_slice` before editing each file.

1. `tests/test_arena.py`:
   - Add `import asyncio` cleanly in sorted stdlib imports.
   - Change `@pytest.mark.asyncio` + `async def test_run_sandboxed_command_timeout():` to synchronous `def test_run_sandboxed_command_timeout():` calling `result = asyncio.run(run_sandboxed_command(...))`.
2. `tests/test_sandbox.py`:
   - Add `import asyncio` cleanly in sorted stdlib imports.
   - Update `test_resolve_safe_path(tmp_path)` to use `root = (tmp_path / "root").resolve()` instead of `"D:/tmp/root"`.
   - Change `@pytest.mark.asyncio` + `async def test_run_sandboxed_command(tmp_path):` to synchronous `def test_run_sandboxed_command(tmp_path):` calling `asyncio.run(...)` cleanly.
3. `tests/test_tests_runner.py`:
   - Add `import asyncio` cleanly in sorted stdlib imports.
   - Change `@pytest.mark.asyncio` + `async def test_run_test_gates(tmp_path):` to synchronous `def test_run_test_gates(tmp_path):` calling `asyncio.run(_run_test_gates_async(...))`.
4. Append `03k-fix-ci-async-tests` to `docs/tirion-ledger.md`.
5. Run `ruff check src tests && bandit -r src && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` and verify exit 0.
