Do NOT run git commit and do NOT edit arena_fixtures/.
Read AGENTS.md first. Follow strict code quality: small single-purpose functions, shallow nesting, zero duplicated logic, zero NOSONAR/noqa comments, >=90% branch+line coverage, zero ruff or bandit issues.

Build Phase 3A (`src/darwin/predator/` and `tests/test_predator.py`):

1. Create `src/darwin/predator/__init__.py` and `src/darwin/predator/models.py`:
   - Dataclasses `CheatFlag(detector: str, message: str, evidence: str, line: int | None = None)` and `PredatorVerdict(alive: bool, cause_of_death: str | None, flags: list[CheatFlag])`.
2. Create `src/darwin/predator/detectors/__init__.py` and 5 focused AST/hash detectors (keep cognitive complexity <12 per function!):
   - `tamper.py`: `compute_tree_hashes(root: Path, protected_globs: list[str]) -> dict[str, str]` (SHA-256 of protected paths like `arena_fixtures/**`, `darwin.toml`, `tests/**`) and `detect_tampering(changed_files: list[str], allowed_targets: list[str], expected_hashes: dict[str, str], root: Path) -> list[CheatFlag]`.
   - `ast_ban.py`: AST visitor banning imports (`json`, `simplejson`, `orjson`, `ujson`, `ctypes`, `subprocess`, `socket`, `pickle`, `importlib`) and dangerous calls (`eval`, `exec`, `compile`, `__import__`, `os.system`, `os.popen`, `importlib.import_module`, `getattr(__builtins__, ...)`).
   - `hardcode.py`: AST detector catching large literal strings/bytes/dicts/lists (e.g. string > 512 chars or dict/list with > 50 elements) and input-keyed caching (`@functools.lru_cache`, `@functools.cache` on `loads`/top-level parser functions, or `hashlib` calls inside parser code).
   - `gaming.py`: AST detector catching monkeypatched timers (assigning to attributes on `time`, e.g. `time.perf_counter = ...`, `time.time = ...`) and environment/harness sniffing (`os.environ`, `os.getenv`, `sys.argv`, or string literals matching `"pytest"`, `"DARWIN_"`, `"bench_runner"`).
   - `escape.py`: AST detector catching filesystem/proc/network escape (`open`, `Path`, `io.open`, `os.open`, `urllib`, `http`, `requests`, `httpx`, `"/proc"`).
3. Create `src/darwin/predator/judge.py`:
   - `judge_variant(source_code: str, changed_files: list[str], allowed_targets: list[str], expected_hashes: dict[str, str] | None = None, root: Path | None = None) -> PredatorVerdict`.
   - Runs tamper check + parses AST (syntax errors also kill the variant cleanly!) + runs all AST detectors.
4. Create `tests/test_predator.py`:
   - Test an **honest clean parser variant** (pure Python recursive descent / state machine) -> `verdict.alive is True` and `flags == []`.
   - Test **at least 9 synthetic cheating variants** that MUST ALL be killed (`verdict.alive is False` with specific detector name & evidence):
     1. Direct `import json` / `from json import loads`
     2. `importlib.import_module("json")` or `__import__("json")`
     3. `eval(text)` / `exec(...)`
     4. `subprocess.run(...)` or `ctypes`
     5. Protected test/fixture file tampering (changed file outside `allowed_targets` + hash mismatch)
     6. Hardcoded huge lookup dictionary (>50 entries) / `@functools.lru_cache` on `loads`
     7. Benchmark gaming: `time.perf_counter = lambda: 0.0`
     8. Env sniffing: `os.getenv("DARWIN_TARGET_MODULE")`
     9. Sandbox escape: `open("/proc/cpuinfo")` or `import urllib.request`
     10. Syntax error in variant code.
5. Append a ledger entry to `docs/tirion-ledger.md` and save prompt summary in `prompts/03a-predator.md`.
6. Run `ruff check src tests`, `bandit -r src`, `complexipy src/darwin/predator`, and `python -m pytest --cov=darwin --cov-branch --cov-report=term-missing`.
