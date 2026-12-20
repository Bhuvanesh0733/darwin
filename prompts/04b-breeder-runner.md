# Phase 4B: Implement Git Worktrees, Headless Tirion Runner & Breeder Loop

Create the execution half of `src/darwin/breeder/` (`worktree.py`, `tirion_runner.py`, `breeder.py`), export key APIs from `src/darwin/breeder/__init__.py`, and add thorough tests in `tests/test_breeder_runner.py`.
Read existing `src/darwin/breeder/__init__.py`, `models.py`, `strategies.py`, `selection.py`, and `docs/tirion-ledger.md` via `read_slice` first.
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`, `subprocess`, or `urllib.request.urlopen`.
Keep every function small (`complexipy` <= 10), zero duplicated logic, shallow nesting, sorted imports.

## 1. `src/darwin/breeder/worktree.py`
Use `run_sandboxed_command`, `build_restricted_env`, `resolve_safe_path` from `darwin.arena.sandbox` (NEVER `subprocess`).
- `find_git_executable() -> str`: uses `shutil.which("git")`, raises `RuntimeError` if not found.
- `validate_branch_name(name: str) -> str`: enforces `^[A-Za-z0-9][A-Za-z0-9/_.-]*$` and rejects `".."`; raises `ValueError` otherwise.
- `_git_env() -> dict[str, str]`: `build_restricted_env(extra_env={k: os.environ[k] for k in ("HOMEDRIVE", "HOMEPATH", "USERPROFILE", "HOME") if k in os.environ})`.
- `_run_git(args: list[str], cwd: Path, allowed_root: Path, timeout_s: float = 30.0) -> CommandResult`: validates git binary, executes via `run_sandboxed_command([git_exe, *args], cwd, allowed_root, timeout_s, _git_env())`, raises `RuntimeError` if `returncode != 0`.
- `ensure_worktree(repo_root: Path, worktree_path: Path, branch_name: str, base_ref: str, allowed_worktrees_root: Path) -> Path`:
  - Validates paths via `resolve_safe_path(worktree_path, allowed_worktrees_root)`, validates `branch_name` and `base_ref` via `validate_branch_name`.
  - If `worktree_path` exists, calls `remove_worktree(...)` first for crash-safe idempotency.
  - Prunes stale worktrees (`git worktree prune`), ensures `safe_wt.parent.mkdir(parents=True, exist_ok=True)`, runs `git worktree add -B <branch_name> <safe_wt> <base_ref>`, returns `safe_wt`.
- `list_changed_files(worktree_path: Path, base_ref: str, allowed_root: Path) -> list[str]`:
  - Validates `base_ref`, runs `git status --porcelain` and `git diff --name-only <base_ref>`, combines into sorted unique POSIX relative path strings cleanly.
- `commit_worktree_changes(worktree_path: Path, allowed_root: Path, files: list[str], message: str) -> str`:
  - Validates each file stays within `worktree_path` via `resolve_safe_path`, stages via `git add -- <files>`, commits via `git commit -m <message> -m "Built-with: Tirion"`, returns `git rev-parse HEAD` stdout trimmed.
- `read_branch_file(repo_root: Path, branch_name: str, rel_path: str) -> str`:
  - Validates `branch_name` via `validate_branch_name` and checks `rel_path` has no `".."` / leading slash (POSIX normalized), runs `git show {branch_name}:{posix_rel}` via `_run_git(..., cwd=repo_root, allowed_root=repo_root)` and returns `stdout`. Used to fetch `parent_b_code` for crossover after worktrees are pruned!
- `remove_worktree(repo_root: Path, worktree_path: Path, allowed_worktrees_root: Path, branch_name: str | None = None, keep_branch: bool = True) -> None`:
  - Resolves `safe_wt`, attempts `git worktree remove --force <safe_wt>` (falling back safely with `shutil.rmtree(safe_wt, ignore_errors=True)` + `git worktree prune` if needed).
  - If `branch_name` and `not keep_branch`, validates `branch_name` and runs `git branch -D <branch_name>` (ignoring non-zero if branch does not exist).

## 2. `src/darwin/breeder/tirion_runner.py`
Use `asyncio` (`run_sandboxed_command`, `build_restricted_env`, `resolve_safe_path` from `darwin.arena.sandbox`), NEVER `subprocess`.
- `TIRION_EXTRA_ENV_KEYS = ("USERPROFILE", "HOME", "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "TIRION_HOME")`
- `@dataclass(frozen=True) class TirionConfig`:
  `provider_profile: str = "google"`, `base_model: str = "gemini-3.1-flash-lite"`, `timeout_s: int = 180`, `max_model_requests: int = 12`, `max_retries: int = 3`, `backoff_base_s: float = 15.0`, `backoff_max_s: float = 65.0`
- `find_tirion_executable() -> Path`: checks `shutil.which("tirion")` or `Path.home() / "AppData" / "Local" / "Programs" / "tirion" / "tirion.exe"`, raises `FileNotFoundError` if neither exists.
- `build_tirion_env(extra_env: dict[str, str] | None = None) -> dict[str, str]`: merges `TIRION_EXTRA_ENV_KEYS` from `os.environ` plus `extra_env` using `build_restricted_env`.
- `is_retryable_failure(returncode: int, stderr: str, error_text: str | None = None) -> bool`: True for `returncode == 75` or tokens `("rate limit", "resource_exhausted", "429", "high demand", "503", "connection lost")` case-insensitively.
- `parse_result_json(result_file: Path, allowed_root: Path) -> dict[str, object]`: reads UTF-8 JSON safely using `resolve_safe_path`, extracting `session_id`, `status`, `input_tokens`, `output_tokens`, `cost_usd`, and `error` cleanly (`estimated_usd_micros / 1_000_000`).
- `run_tirion_mutation_async(spec: BreedSpec, prompt_text: str, artifacts_root: Path, tirion_cfg: TirionConfig, extra_env: dict[str, str] | None = None, sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep) -> BreedResult` (plus sync wrapper `run_tirion_mutation(...)`):
  - Writes UTF-8 prompt file inside `artifacts_root` (via `resolve_safe_path`), runs `[str(exe), "-C", str(spec.worktree_path), "--build-provider-profile", tirion_cfg.provider_profile, "--build-base-model", tirion_cfg.base_model, "--no-subagents", "--no-memory-auto-save", "--prompt-permission-mode", "auto-approve-ask", "--format", "result-json", "--result-file", str(res_file), "--max-model-requests", str(tirion_cfg.max_model_requests), "--timeout", str(tirion_cfg.timeout_s), "-p", f"@{prompt_file}"]` via `run_sandboxed_command(..., cwd=spec.worktree_path, allowed_root=spec.worktree_path, timeout_s=float(tirion_cfg.timeout_s) + 30.0, env=build_tirion_env(extra_env))`.
  - Retries with exponential backoff `min(backoff_max_s, backoff_base_s * (2 ** attempt))` when retryable.
- `check_vortex_status(repo_root: Path) -> dict[str, object] | None`: executes `[str(find_tirion_executable()), "vortex", "status", "--json"]`, returns parsed JSON dict on `returncode == 0`, else `None` (handles missing Tirion or JSON error gracefully returning `None`).

## 3. `src/darwin/breeder/breeder.py`
- `@dataclass(frozen=True) class GenerationOutcome`:
  `generation: int`, `breed_results: list[BreedResult]`, `evaluations: list[EvaluationResult]`, `survivors: list[EvaluationResult]`, `pareto: list[EvaluationResult]`, `champion: EvaluationResult | None`
- `format_parent_summary(res: EvaluationResult | None, baseline: BaselineMetrics) -> str`: concise metrics text for prompts.
- `update_strategy_stats(stats: dict[str, StrategyStats], strategy: str, survived: bool, fitness_total: float) -> dict[str, StrategyStats]`: returns updated dict cleanly without mutation surprises.
- `run_generation_async(...)` and sync `run_generation(...)`:
  Accepts `generation: int`, `run_id: str`, `parent_pool: list[EvaluationResult]`, `parent_branches: dict[str, str]`, `strategy_stats: dict[str, StrategyStats]`, `repo_root: Path`, `worktrees_root: Path`, `artifacts_root: Path`, `corpus_path: Path`, `baseline: BaselineMetrics`, `config: DarwinConfig`, `tirion_cfg: TirionConfig`, `fuzz_seed: int = 1337`, `bench_runs: int = 5`, `allow_holdout: bool = True`, `expected_hashes: dict[str, str] | None = None`, `base_seed_branch: str = "ancestor"`:
  - Picks `select_parents(parent_pool, config.evolution.population, config.evolution.crossover_count, config.evolution.tournament_k, seed=fuzz_seed + generation)` and `chooser = SeededChooser(fuzz_seed + generation)`.
  - Picks strategy per child with `pick_strategy(strategy_stats, chooser)`.
  - Uses `asyncio.Semaphore(max(1, config.evolution.concurrency))` to run children concurrently through a small helper `_breed_and_evaluate_child(...)`:
    1. Ensure isolated worktree on branch `evo/{run_id}/g{generation:02d}-c{idx:02d}` from parent's branch (`parent_branches.get(pa.variant_id, base_seed_branch)`).
    2. Build mutation or crossover prompt (`build_mutation_prompt` / `build_crossover_prompt`, loading `parent_b_code` via `read_branch_file(repo_root, parent_branches.get(pb.variant_id, base_seed_branch), target_rel_path)` when `pb is not None`).
    3. Run `run_tirion_mutation_async(...)`.
    4. If `not breed_res.success`: cleanup worktree (`keep_branch=False`) and return dead `EvaluationResult` cleanly (`PredatorVerdict(False, breed_res.error or "Breed failed", [])`).
    5. Gather `changed = list_changed_files(...)`; evaluate via `asyncio.to_thread(evaluate_variant, ...)`.
    6. If `eval_res.alive`: commit changes in worktree (`commit_worktree_changes` with `Built-with: Tirion`) and record `parent_branches[variant_id] = branch_name`; remove worktree (`keep_branch=eval_res.alive`).
  - Ranks survivors (`alive and fitness.gates_passed`) limited to `config.evolution.survivors` descending by `fitness.total`, computes `pareto_front`, updates `strategy_stats`, returns `GenerationOutcome`.

## 4. Update `src/darwin/breeder/__init__.py` & Create `tests/test_breeder_runner.py`
- Export `GenerationOutcome`, `TirionConfig`, `check_vortex_status`, `commit_worktree_changes`, `ensure_worktree`, `list_changed_files`, `read_branch_file`, `remove_worktree`, `run_generation`, `run_tirion_mutation`.
- Run `ruff check --fix tests/test_breeder_core.py` to remove the 3 unused imports in `test_breeder_core.py`.
- In `tests/test_breeder_runner.py`:
  - Mock `run_sandboxed_command` (`AsyncMock`), test `ensure_worktree`, `list_changed_files`, `commit_worktree_changes`, `read_branch_file`, `remove_worktree`, `validate_branch_name` (bad chars / `..` / `-flag`).
  - Test `TirionConfig`, `build_tirion_env`, `is_retryable_failure`, `parse_result_json`, `run_tirion_mutation` (success + retry on 429 then pass + non-retryable failure + exhausted retries), `check_vortex_status` (available / failing / missing).
  - Test `run_generation` with 2-child `DarwinConfig` (monkeypatching `ensure_worktree`, `run_tirion_mutation_async`, `list_changed_files`, `evaluate_variant`, `commit_worktree_changes`, `remove_worktree`), covering 1 killed breeder fail + 1 crossover survivor updating `parent_branches`, `strategy_stats`, `pareto`, and `champion`.
- Update `docs/tirion-ledger.md` with `04b-breeder-runner`.
- Run `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`.
