# Phase 5A: Atomic State Machine, Hash-Chained Ledger & Keep-Awake

Create `src/darwin/orchestrator/` state, hash-chained `events.jsonl` ledger, and Windows keep-awake utilities with full tests in `tests/test_orchestrator_state.py`.
Do NOT run `git commit` or `git push`. NEVER use `import subprocess`, `import random`, `# NOSONAR`, `# noqa`, `# nosec`, or bare `except Exception`.
Keep functions small (`complexipy` <= 10), zero duplicated logic, shallow nesting, sorted imports, all paths checked via `resolve_safe_path` from `darwin.arena.sandbox`.

## 1. Files to Create
1. `src/darwin/orchestrator/__init__.py` — Export `ChildProgress`, `KeepAwakeGuard`, `LedgerEvent`, `RunState`, `advance_child_stage`, `append_event`, `load_state`, `next_pending_children`, `save_state`, `verify_chain` (isort-sorted `__all__`).
2. `src/darwin/orchestrator/models.py`:
   - `GENERATION_STAGES = ("PLANNED", "BRED", "EVALUATED", "JUDGED", "COMPLETED", "STOPPED")`
   - `@dataclass(frozen=True) class ChildProgress`: `variant_id: str`, `stage: str`, `branch_name: str`, `strategy: str`, `alive: bool = False`, `fitness: float = 0.0`, `speedup: float = 1.0`, `complexity: int = 0`
   - `@dataclass(frozen=True) class RunState`: `run_id: str`, `generation: int`, `stage: str`, `target_rel_path: str`, `base_branch: str`, `children: dict[str, ChildProgress]`, `parent_branches: dict[str, str]`, `survivor_ids: list[str]`, `champion_id: str | None`, `best_fitness: float`, `plateau_count: int`, `strategy_stats: dict[str, StrategyStats]`, `started_utc: str`, `updated_utc: str`, `resumed_count: int = 0`
   - `@dataclass(frozen=True) class LedgerEvent`: `seq: int`, `utc: str`, `ist: str`, `prev_sha256: str`, `event: str`, `payload: dict[str, object]`, `sha256: str`
3. `src/darwin/orchestrator/state.py`:
   - `state_to_dict(state: RunState) -> dict[str, object]` and `state_from_dict(data: dict[str, object]) -> RunState` (cleanly serializing `ChildProgress` & `StrategyStats`).
   - `save_state(state: RunState, state_path: Path, run_dir: Path) -> Path`: validates `state_path` via `resolve_safe_path(state_path, run_dir)`, ensures parent dir, writes temp file `.state.tmp`, `flush()` + `os.fsync(f.fileno())`, `os.replace(tmp, safe_path)`.
   - `load_state(state_path: Path, run_dir: Path) -> RunState`: resolves safely and parses JSON via `state_from_dict`.
   - `advance_child_stage(state: RunState, child: ChildProgress, updated_utc: str | None = None) -> RunState`: validates `child.stage in GENERATION_STAGES`, updates `children` immutably via `dataclasses.replace`.
   - `next_pending_children(state: RunState) -> list[str]`: returns sorted `variant_id`s in `state.children` whose stage != `"JUDGED"`.
4. `src/darwin/orchestrator/ledger.py`:
   - `GENESIS_HASH = "0" * 64`
   - `format_timestamps() -> tuple[str, str]`: returns `(utc_iso, ist_iso)` using `datetime.now(UTC)` and `timezone(timedelta(hours=5, minutes=30))`.
   - `canonical_event_hash(seq: int, utc: str, ist: str, prev_sha256: str, event: str, payload: dict[str, object]) -> str`: SHA-256 hex of compact sorted JSON (`separators=(",", ":")`, `sort_keys=True`).
   - `append_event(events_path: Path, run_dir: Path, event: str, payload: dict[str, object] | None = None) -> LedgerEvent`:
     - Validates via `resolve_safe_path`, finds `last` non-empty line if file exists to get `seq = last.seq + 1` and `prev_sha256 = last.sha256` (otherwise `0`, `GENESIS_HASH`).
     - Appends JSON line, calls `flush()` + `os.fsync(f.fileno())`, returns `LedgerEvent`.
   - `verify_chain(events_path: Path, run_dir: Path) -> tuple[bool, int, str]`:
     - Validates via `resolve_safe_path`. If missing or empty returns `(True, 0, "empty")`.
     - Verifies each line JSON has valid fields, `seq == expected_seq`, `prev_sha256 == expected_prev`, and `sha256 == canonical_event_hash(...)`. Returns `(False, idx, reason)` on mismatch or `(True, count, "ok")` when intact.
5. `src/darwin/orchestrator/keep_awake.py`:
   - `ES_CONTINUOUS = 0x80000000`, `ES_SYSTEM_REQUIRED = 0x00000001`.
   - `set_keep_awake(active: bool) -> bool`: if `sys.platform != "win32"` returns `False`; otherwise invokes `ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED if active else ES_CONTINUOUS)` cleanly (`getattr(ctypes, "windll", None)` so Linux ruff/type checks don't choke!).
   - `class KeepAwakeGuard`: context manager calling `set_keep_awake(True)` on `__enter__` and `set_keep_awake(False)` on `__exit__`.

## 2. Tests (`tests/test_orchestrator_state.py`)
- Test `save_state` / `load_state` round-trip, path traversal `ValueError`, invalid stage `ValueError`, `advance_child_stage`, `next_pending_children`.
- Test `append_event` + `verify_chain` passing across 4+ events, verifying IST (`+05:30`) & UTC timestamps, detecting payload tampering, prev-hash tampering, deleted line / seq mismatch, invalid JSON line, and empty file.
- Test `set_keep_awake` and `KeepAwakeGuard` (mocking `sys.platform` `"linux"` vs `"win32"` with fake `ctypes.windll.kernel32`).
- Update `docs/tirion-ledger.md` concisely (`05a-orchestrator-state`).
- Run `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`.
