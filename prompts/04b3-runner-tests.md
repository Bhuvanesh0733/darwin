# Phase 4B-3: Polish Runner Edge Cases & Complete `tests/test_breeder_runner.py`

Call `read_slice` on `src/darwin/breeder/tirion_runner.py`, `src/darwin/breeder/worktree.py`, `tests/test_breeder_runner.py`, and `docs/tirion-ledger.md` first.
Do NOT run `git commit` or `git push`. Do NOT edit `breeder.py`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`, `import subprocess`, or bare `except Exception`.

## 1. Small Polish in `tirion_runner.py` & `worktree.py`
- `src/darwin/breeder/tirion_runner.py`:
  - Call `artifacts_root.mkdir(parents=True, exist_ok=True)` before resolving/writing `prompt_file`.
  - When `res.returncode == 0`, wrap `parse_result_json(res_file, artifacts_root)` in `try ... except (FileNotFoundError, json.JSONDecodeError): parsed = {}` so missing/empty result files never crash cleanly mocked or partial runs.
- `src/darwin/breeder/worktree.py`:
  - In `list_changed_files_async`: handle `git status --porcelain` lines cleanly (`entry = line[3:].strip()` if `len(line) > 3` else `line.strip()`, and if `" -> "` in `entry`: `entry = entry.split(" -> ")[-1].strip()`).

## 2. Overwrite `tests/test_breeder_runner.py` (>= 92% coverage on `worktree.py` & `tirion_runner.py`)
Keep sorted imports (`ruff` clean) and synchronous `def test_...` helpers (`NO @pytest.mark.asyncio`).
- `worktree.py` tests (monkeypatching `darwin.breeder.worktree.run_sandboxed_command` cleanly):
  - `find_git_executable`: found vs missing (`shutil.which` None -> `RuntimeError`).
  - `validate_branch_name`: accepts `"evo/r1/g01-c00"`, rejects `".."`, `"-bad"`, `"bad space"`.
  - `ensure_worktree` & existing directory removal fallback (`worktree_path.mkdir()` before call) + `_run_git` error (`returncode=1` -> `RuntimeError`).
  - `list_changed_files`: parses `M  targets/a.py` + `R  old.py -> targets/new.py` + diff output.
  - `commit_worktree_changes`: valid staging/commit/rev-parse SHA + outside worktree path raises `ValueError`.
  - `read_branch_file`: returns stdout + rejects `"../secret"` / `"/abs"` (`ValueError`).
  - `remove_worktree`: calls `worktree remove` + deletes branch when `keep_branch=False` + `rmtree` + prune fallback if dir still exists.
- `tirion_runner.py` tests (monkeypatching `darwin.breeder.tirion_runner.run_sandboxed_command` & `find_tirion_executable`):
  - `find_tirion_executable`: `shutil.which` hit, home AppData fallback, missing raises `FileNotFoundError`.
  - `build_tirion_env`: preserves `USERPROFILE`/`LOCALAPPDATA` + `extra_env`, strips unrelated `OPENAI_API_KEY` if not in `extra_env`.
  - `parse_result_json`: parses real nested Tirion JSON (`outcome.status`, `usage.turn.{input_tokens, output_tokens, estimated_usd_micros}`) + rejects path outside `allowed_root` (`ValueError`).
  - `is_retryable_failure`: exit `75`, `"rate limit"`, `"RESOURCE_EXHAUSTED"`, `"503"`, and non-retryable syntax failure.
  - `run_tirion_mutation` & `run_tirion_mutation_async`:
    1. Success writing `res-{variant_id}.json`, verifies tokens & `cost_usd` (`0.005`), `changed_files=[]`.
    2. Retries once when attempt 1 fails with `RESOURCE_EXHAUSTED` (passing async noop `sleep_fn`), succeeds on attempt 2.
    3. Exhausts retries -> returns `BreedResult(success=False, ...)`.
    4. Non-retryable failure -> returns `BreedResult(success=False, ...)` immediately after 1 call.
  - `check_vortex_status`: exit 0 JSON -> dict; non-zero exit -> `None`; `FileNotFoundError` -> `None`.

## 3. Verify & Ledger
- Append `04b3-runner-tests` to `docs/tirion-ledger.md`.
- Run `ruff check --fix src tests && ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`.
