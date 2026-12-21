# Fix `tests/test_cli.py`, Clean `tirion_runner.py` & `cli.py`, Verify ALL 4 Gates

## Rules
- NEVER run ANY git command (`git commit`, `git checkout`, etc.).
- NEVER use `# NOSONAR`, `# noqa`, `# nosec`, or bare `except Exception`.

## Step 1: Read Relevant Files
Inspect via `read_slice`:
- `src/darwin/breeder/tirion_runner.py` (lines 45–80)
- `src/darwin/cli.py` (lines 48–92)
- `src/darwin/arena/models.py` (for `BaselineMetrics` fields)
- `darwin.toml`
- `tests/test_cli.py`
- `tests/test_orchestrator_state.py` (lines 1–20)

## Step 2: Clean Edits
1. In `src/darwin/breeder/tirion_runner.py`: restore `TirionConfig` back to pure `@dataclass(frozen=True)` without custom `__init__` or `model: str | None = None` (`base_model` already holds the model name).
2. In `src/darwin/cli.py`: pass `base_model=args.model` (instead of `model=args.model`) into `TirionConfig(...)`.
3. In `tests/test_cli.py`:
   - Remove unused/unsorted imports (`ruff` clean).
   - In `test_verify_chain_cmd`: also test valid chain (`verify_chain` exit `0`) + traversal path error (exit `1`).
   - In `test_reconcile_cmd`: use `monkeypatch.chdir(tmp_path)` (and `save_state(...)`), plus error test on missing run dir -> exit `1`.
   - In `test_evolve_cmd`: use `monkeypatch.chdir(tmp_path)`, write a valid minimal `darwin.toml` in `tmp_path` matching `darwin.toml`, and write a complete `baseline.json` containing ALL `BaselineMetrics` fields (`median_ms`, `throughput_mb_s`, `total_complexity`, `max_function_complexity`, `ruff_issues`, `bandit_issues`, `loc`), plus test error exit `1` on invalid path.
4. In `tests/test_orchestrator_state.py`: run `ruff check --fix src tests` to sort/clean unused imports.

## Step 3: Verify ALL 4 Gates Exit 0
Run ALL FOUR and fix until exit 0:
1. `ruff check src tests`
2. `bandit -r src`
3. `complexipy src/darwin`
4. `python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`
