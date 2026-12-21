# Phase 8B: Set `timeout_s=120` in `src/darwin/cli.py`

NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

In `src/darwin/cli.py` line 81: replace `timeout_s=min(120, updated_config.evolution.timeout_s),` with `timeout_s=120,`.
Run `python -m pytest -p no:asyncio tests/test_cli.py tests/test_supervisor.py` and confirm exit 0.
