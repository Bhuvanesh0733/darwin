Do NOT run git commit and do NOT edit arena_fixtures/.
Fix the ruff errors and missing test coverage in `src/darwin/predator/` and `tests/test_predator.py`:

1. `src/darwin/predator/detectors/tamper.py`:
   - Add missing `import hashlib` and `from pathlib import Path` (and sort imports).
   - Flag ANY file in `changed_files` whose normalized path is not in normalized `allowed_targets` (`Diff outside allowed targets`), AND check every path in `expected_hashes` against disk (if missing or SHA-256 mismatch, append a `CheatFlag(detector="tamper", ...)`).
2. `src/darwin/predator/detectors/hardcode.py`:
   - Remove deprecated `visit_Str` (Python 3.14 uses `visit_Constant` for strings/bytes).
   - Fix `SIM102` in `visit_BinOp` by combining nested `if`s or extracting a small helper.
   - Also flag `@lru_cache` / `@cache` decorators on functions and `hashlib` imports/calls as input-keyed caching.
3. `src/darwin/predator/detectors/ast_ban.py` and `src/darwin/predator/detectors/gaming.py`:
   - Fix all `SIM102` nested `if` issues by combining conditions cleanly.
4. `tests/test_predator.py`:
   - Add tests for `compute_tree_hashes` + `detect_tampering` (both out-of-scope diff and protected-file hash mismatch using `tmp_path`).
   - Add tests for `from json import loads`, `importlib.import_module("json")`, `os.system("echo hi")`, huge string literal (>512 chars), huge list/dict literal (>50 items), and `@lru_cache` input-keyed caching.
5. Append this fix to `docs/tirion-ledger.md`.
6. Run `ruff check src tests`, `bandit -r src`, `complexipy src/darwin/predator`, and `python -m pytest --cov=darwin --cov-branch --cov-report=term-missing` to confirm 0 ruff issues, 0 bandit issues, max complexity <=15, and >=90% total coverage.
