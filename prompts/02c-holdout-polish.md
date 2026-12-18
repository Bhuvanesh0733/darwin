Do NOT run git commit. Make these exact final fixes to Phase 2A before freezing `arena_fixtures/`:

1. `scripts/generate_holdout.py`: Separate `valid_cases` (40+ tricky valid JSON strings including nested objects, unicode escapes, surrogates, scientific numbers, booleans/nulls) and `invalid_cases` (15+ malformed JSON strings like `'invalid'`, `'{"a": 1'`, `'[1, 2'`, `'truee'`, `'1.2.3'`, `'[1,]'`, `'{"a":1,}'`). In `run_holdout(target_module_name: str) -> dict`:
   - Compare every `valid_cases` item against `json.loads(c)` (increment `passed` on match, `failed` on mismatch or exception).
   - For every `invalid_cases` item, increment `passed` ONLY if `target.loads(c)` raises `ValueError`, else `failed += 1`.
   - If `.holdout/holdout_corpus.json` exists, parse the full corpus text once with `target.loads` and compare against `json.loads` (`passed += 1` if equal else `failed += 1`).
   - Remove unused `import sys`.
2. `arena_fixtures/bench/bench_runner.py`: Remove unused `json` from `script_code` (`import sys, importlib, time` only).
3. `tests/test_fixtures_smoke.py`: Sort imports and assert `res["failed"] == 0` and `res["passed"] >= 50` when calling `run_holdout("json")`.
4. Append a brief entry to `docs/tirion-ledger.md`.
5. Run `ruff check src tests arena_fixtures scripts`, `bandit -r src`, `python -m pytest --cov=darwin --cov-branch --cov-report=term-missing`, and `DARWIN_TARGET_MODULE=json python -m pytest arena_fixtures/public_tests`.
