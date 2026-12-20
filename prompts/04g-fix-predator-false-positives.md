# Fix Predator False Positives (`tamper.py` CRLF & `hardcode.py` Arithmetic Mult)

Call `read_slice` on `src/darwin/predator/detectors/tamper.py`, `src/darwin/predator/detectors/hardcode.py`, `tests/test_predator.py`, and `docs/tirion-ledger.md` first.
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`. Keep `complexipy` <= 10.

1. **`src/darwin/predator/detectors/tamper.py`**:
   - Extract helper `_hash_file(path: Path) -> str`: returns `hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()` (normalizing `\r\n` -> `\n` so Windows Git CRLF checkouts across worktrees match identically while still detecting every code edit).
   - Normalize paths using `.as_posix()` consistently in `compute_tree_hashes` and `detect_tampering`.
2. **`src/darwin/predator/detectors/hardcode.py`**:
   - Update `visit_BinOp`: flag `"Large multiplication"` ONLY when one side is `_is_large_int(node)` (`int > 50`) AND the other side is a container or string/bytes literal (`_is_sequence_or_container(other)`: `isinstance(other, (ast.List, ast.Dict, ast.Tuple, ast.Set))` or `(isinstance(other, ast.Constant) and isinstance(other.value, (str, bytes)))`). NEVER flag pure numeric arithmetic like `(hi - 0xD800) * 0x400`!
3. **`tests/test_predator.py`**:
   - Keep existing `{'a': 1} * 60` cheat test killed AND add tests verifying:
     - Unicode surrogate arithmetic `cp = 0x10000 + (hi - 0xD800) * 0x400 + (lo - 0xDC00)` **survives** (`alive is True`)!
     - `'a' * 100` string multiplication is **killed** (`alive is False`).
     - `tamper.py` handles `\r\n` vs `\n` line endings identically without false tamper flag, while 1 real byte change still fails!
4. Append `04g-fix-predator-false-positives` to `docs/tirion-ledger.md`.
5. Run `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` and verify exit 0.
