# Phase 4B-1: Fix `worktree.py`, `tirion_runner.py` & Complete `tests/test_breeder_runner.py`

Call `read_slice` before editing any existing file. Do NOT run `git commit` or `git push`. Do NOT edit `breeder.py` yet.
NEVER use `import subprocess`, `# NOSONAR`, `# noqa`, `# nosec`, or bare `except Exception`.
Keep sorted imports (`collections.abc`, stdlib, third-party, first-party), small functions (`complexipy` <= 10).

## 1. Rewrite `src/darwin/breeder/worktree.py`
- Remove `import subprocess`, remove duplicate `CommandResult` class (import `CommandResult` from `darwin.arena.models`).
- Remove `asyncio.get_event_loop()` (broken in Python 3.14!); implement clean `*_async` functions plus `asyncio.run(...)` sync wrappers (`ensure_worktree`, `list_changed_files`, `commit_worktree_changes`, `read_branch_file`, `remove_worktree`).
- In `_run_git(args: list[str], cwd: Path, allowed_root: Path, timeout_s: float = 30.0, check: bool = True) -> CommandResult`:
  - Call `run_sandboxed_command([find_git_executable(), *args], cwd, allowed_root, timeout_s, _git_env())`.
  - If `check and res.returncode != 0`: raise `RuntimeError(f"git {' '.join(args[:2])} failed: {res.stderr}")`.
  - Return `res`.
- `_git_env()` includes `HOMEDRIVE`, `HOMEPATH`, `USERPROFILE`, `HOME`, `GIT_CONFIG_GLOBAL` via `build_restricted_env`.
- Implement async + sync wrappers:
  - `ensure_worktree_async` / `ensure_worktree`: validates `worktree_path` under `allowed_worktrees_root`, validates `branch_name` and `base_ref`, removes existing `safe_wt` first if it exists, runs `git worktree prune` (`check=False`), `safe_wt.parent.mkdir(parents=True, exist_ok=True)`, runs `git worktree add -B <branch_name> <safe_wt> <base_ref>`.
  - `list_changed_files_async` / `list_changed_files`: runs `git status --porcelain` + `git diff --name-only <base_ref>`, returns sorted unique POSIX relative paths (note `line[3:]` or handling renamed paths `->` cleanly without mis-splitting spaces).
  - `commit_worktree_changes_async` / `commit_worktree_changes`: validates each file with `resolve_safe_path(worktree_path / f, worktree_path)`, runs `git add -- <files>`, `git commit -m <message> -m "Built-with: Tirion"`, returns `git rev-parse HEAD` stdout stripped.
  - `read_branch_file_async` / `read_branch_file`: validates `branch_name` and rejects `".."` or leading `"/"` in `rel_path` (normalize `\` to `/`), returns `git show {branch_name}:{posix_rel}` stdout.
  - `remove_worktree_async` / `remove_worktree`: runs `git worktree remove --force <safe_wt>` with `check=False`; if `safe_wt.exists()`, calls `shutil.rmtree(safe_wt, ignore_errors=True)` + `git worktree prune` (`check=False`). If `branch_name` and `not keep_branch`, runs `git branch -D <branch_name>` (`check=False`). Zero `except Exception`!

## 2. Rewrite `src/darwin/breeder/tirion_runner.py`
- Remove `import subprocess` completely, replace `typing.Awaitable/Callable` with `from collections.abc import Awaitable, Callable`, sort imports cleanly.
- Fix `parse_result_json(result_file: Path, allowed_root: Path)`:
  - Resolve with `resolve_safe_path(result_file, allowed_root)`.
  - Read real Tirion JSON schema safely:
    `outcome = data.get("outcome") or {}` -> `status = outcome.get("status") or data.get("status")`,
    `usage = data.get("usage") or {}` -> `turn = usage.get("turn") or {}` -> `input_tokens = int(turn.get("input_tokens", data.get("input_tokens", 0)) or 0)`, `output_tokens = int(turn.get("output_tokens", data.get("output_tokens", 0)) or 0)`, `cost_usd = float(turn.get("estimated_usd_micros", data.get("estimated_usd_micros", 0)) or 0) / 1_000_000`.
- In `run_tirion_mutation_async`:
  - Resolve both `prompt_file = resolve_safe_path(artifacts_root / f"prompt-{spec.variant_id}.md", artifacts_root)` and `res_file = resolve_safe_path(artifacts_root / f"res-{spec.variant_id}.json", artifacts_root)`.
  - Write `prompt_file.write_text(prompt_text, encoding="utf-8")`.
  - Use `build_tirion_env(extra_env)` safely.
  - Check BOTH `res.returncode == 0` AND parsed result file if it exists (handle `FileNotFoundError` / `json.JSONDecodeError` cleanly without crashing if Tirion exited 0 with empty JSON).
  - Include parsed `error` in `is_retryable_failure(res.returncode, res.stderr, error_text)` cleanly!
- Fix `check_vortex_status_async` / `check_vortex_status(repo_root: Path) -> dict[str, object] | None`:
  - Use `run_sandboxed_command([str(exe), "vortex", "status", "--json"], repo_root, repo_root, 15.0, build_tirion_env())` cleanly inside `try ... except (FileNotFoundError, OSError, ValueError, json.JSONDecodeError): return None` (NO `subprocess`, NO `except Exception`, NO `pass`!).

## 3. Rewrite `tests/test_breeder_runner.py`
Test every branch of `worktree.py` and `tirion_runner.py` cleanly (>= 90% coverage on both files, NO placeholder `assert True`):
- `worktree.py`:
  - `validate_branch_name` (valid/invalid `..`, `-flag`, spaces), `find_git_executable` (`which` None -> `RuntimeError`).
  - Mock `darwin.breeder.worktree.run_sandboxed_command` (`AsyncMock`): test `ensure_worktree` (fresh & existing dir removal), `list_changed_files`, `commit_worktree_changes` (valid + outside-worktree `ValueError`), `read_branch_file` (valid + `..` `ValueError`), `remove_worktree` (`keep_branch=False` deletes branch + rmtree fallback), `_run_git` error (`returncode=1` -> `RuntimeError`).
- `tirion_runner.py`:
  - `find_tirion_executable` (mock `shutil.which` & missing fallback), `build_tirion_env`, `is_retryable_failure`.
  - `parse_result_json` on nested Tirion schema (`{"session_id": "s1", "outcome": {"status": "completed"}, "usage": {"turn": {"input_tokens": 100, "output_tokens": 20, "estimated_usd_micros": 5000}}}`) AND path traversal check (`ValueError`).
  - Mock `darwin.breeder.tirion_runner.run_sandboxed_command` (`AsyncMock`) & `find_tirion_executable`:
    - Success (writes `res_file` JSON, verifies token/cost fields parsed).
    - Retry once on 429 (`returncode=1`, `"RESOURCE_EXHAUSTED"`), succeed on 2nd attempt (zero real sleep using async noop `sleep_fn`).
    - Exhaust retries -> returns `BreedResult(success=False, ...)`.
    - Non-retryable failure -> returns `BreedResult(success=False, ...)` immediately.
  - `check_vortex_status`: exit 0 valid JSON -> dict; non-zero exit -> `None`; missing exe -> `None`.

## 4. Verify
Run `ruff check --fix tests/test_breeder_core.py src/darwin/breeder/worktree.py src/darwin/breeder/tirion_runner.py tests/test_breeder_runner.py` AND `ruff check src tests && bandit -r src && complexipy src/darwin/breeder && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing tests/test_breeder_runner.py tests/test_breeder_core.py`.
