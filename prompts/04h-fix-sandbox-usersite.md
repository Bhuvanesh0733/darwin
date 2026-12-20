# Tiny Fix: Include `site.getusersitepackages()` in `tests_runner.py` & `bench.py` PYTHONPATH

Call `read_slice` on `src/darwin/arena/tests_runner.py`, `src/darwin/arena/bench.py`, `src/darwin/arena/sandbox.py`, and `docs/tirion-ledger.md` first.
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

1. In `src/darwin/arena/sandbox.py`:
   - Add small helper `runtime_pythonpath(worktree_root: Path, repo_root: Path) -> list[Path]`:
     returns `[worktree_root, repo_root]` plus `[Path(user_site)]` (when `site.getusersitepackages()` exists) so isolated test/benchmark subprocesses find `--user`-installed packages (`pytest`/`hypothesis`/`pygments`) without leaking `APPDATA`/`USERPROFILE` or secrets, and without changing `build_restricted_env()`'s direct contract.
2. In `src/darwin/arena/tests_runner.py` and `src/darwin/arena/bench.py`:
   - Replace `[worktree_root, repo_root]` with `runtime_pythonpath(worktree_root, repo_root)`.
3. In `tests/test_sandbox.py`:
   - Add a brief assertion on `runtime_pythonpath(tmp_path, tmp_path)` verifying `tmp_path` is first and second cleanly.
4. Append `04h-fix-sandbox-usersite` to `docs/tirion-ledger.md`.
5. Run `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` and verify exit 0.
