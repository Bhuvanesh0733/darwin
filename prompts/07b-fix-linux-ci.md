# Phase 7B: Fix Ubuntu CI `ctypes.windll` Test Bug

NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

In `tests/test_orchestrator_state.py` lines 52 and 63:
- Add `raising=False` to both `monkeypatch.setattr(sys.modules["ctypes"], "windll", ..., raising=False)` calls so tests pass on Linux/Ubuntu where `ctypes.windll` does not exist!
- Run `python -m pytest -p no:asyncio tests/test_orchestrator_state.py` and confirm exit 0.
