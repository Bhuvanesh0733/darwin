# Tiny Fix: `test_sonarcloud_client` & Ruff Import Order

Do NOT edit `src/` and do NOT run `git commit`.

1. Call `read_slice` on `tests/test_arena.py` lines 108-151, then patch `test_sonarcloud_client`:
   - Add `reason = "OK"` on `MockConnection` and `reason = "Server Error"` on `MockConnection500`.
   - Replace lines 139-141 (`with pytest.raises(ValueError): client_unauth.fetch_quality_gate("main")`) with:
     ```python
     assert client_unauth.fetch_open_issues("main") == []
     ```
2. Run `ruff check --fix tests/test_arena.py tests/test_evaluator.py` and verify `ruff check src tests && bandit -r src && python -m pytest --cov=darwin --cov-branch --cov-report=term-missing` passes completely (exit 0).
3. Update `docs/tirion-ledger.md` concisely for `03j-fix-one-test`.
