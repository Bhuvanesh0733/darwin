# Tiny Polish: Keep `tests/test_breeder_runner.py` Inside `tmp_path`

Call `read_slice` first on `tests/test_breeder_runner.py` lines 130-168 and `src/darwin/breeder/tirion_runner.py` lines 140-156.
Do NOT run `git commit` or `git push`.

1. In `tests/test_breeder_runner.py`: update `def test_run_tirion_mutation_async(tmp_path):` (pass `tmp_path` fixture instead of `Path(".")` for `artifacts_root` so running pytest never creates `prompt-v1.md` in the repo root!). Verify no `prompt-v1.md` exists in `.`.
2. In `src/darwin/breeder/tirion_runner.py` line 153: use `error=f"Tirion failed: {error_text or res.stderr}"`.
3. Run `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` and verify exit 0 and `git status` shows no stray `prompt-v1.md`.
