# Phase 4A: Implement Breeder Models, Mutation Strategies & Parent Selection

Create the first half of the Breeder package (`src/darwin/breeder/`) and comprehensive unit tests (`tests/test_breeder_core.py`).
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`, `subprocess`, or `urllib.request.urlopen`.
Keep every function small (`complexipy` <= 10), zero duplicated logic, shallow nesting, sorted imports.

## 1. Files to Create
1. `src/darwin/breeder/__init__.py` — Export `BreedResult`, `BreedSpec`, `MutationStrategy`, `StrategyStats`, `STRATEGIES`, `build_crossover_prompt`, `build_mutation_prompt`, `pick_strategy`, `select_parents`, `select_tournament`.
2. `src/darwin/breeder/models.py` — Frozen dataclasses:
   - `MutationStrategy(name: str, title: str, guidance: str, focus: str)`
   - `StrategyStats(attempts: int = 0, survivors: int = 0, total_reward: float = 0.0)`
   - `BreedSpec(variant_id: str, generation: int, child_index: int, strategy: str, parent_ids: tuple[str, ...], parent_branch: str, branch_name: str, worktree_path: Path, is_crossover: bool = False, parent_b_id: str | None = None, parent_b_code: str | None = None)`
   - `BreedResult(spec: BreedSpec, success: bool, session_id: str | None, duration_s: float, input_tokens: int, output_tokens: int, cost_usd: float, changed_files: list[str], error: str | None = None)`
3. `src/darwin/breeder/strategies.py`:
   - `BANNED_HINT`: clear reminder that `json`, `_json`, `orjson`, `ujson`, `msgpack`, `yaml`, `pickle`, `marshal`, `ast`, `eval`, `exec`, `importlib`, `subprocess`, `socket`, `urllib`, `http`, `lru_cache`, `cache`, hardcoded answers, and touching files outside the target file are strictly forbidden and killed immediately by Predator.
   - `STRATEGIES: tuple[MutationStrategy, ...]` with at least **10 distinct optimization/refactoring strategies** for pure-Python JSON parsing:
     1. `cursor_scanner` — Index-based cursor `(text, pos)` scanning instead of slice copies.
     2. `dispatch_table` — First-char jump table / dict dispatch replacing long `if/elif` chains.
     3. `whitespace_regex` — Precompiled regex `[ \t\r\n]*` span jumping via `.match(text, pos).end()`.
     4. `fast_string_scan` — C-speed `text.find('"', pos)` + `'\\'` check for unescaped plain strings.
     5. `number_regex_parse` — Precompiled strict JSON number regex + direct `int()` / `float()`.
     6. `literal_fastpath` — Fixed-offset `text.startswith("true" | "false" | "null", pos)` checks.
     7. `flat_decomposition` — Decompose complex functions into crisp helpers with `complexipy` <= 8 per function.
     8. `container_hotloop` — Tighten array & object parsing loops (local references, explicit nesting guard).
     9. `escape_lookup_chunks` — Slice chunk list + lookup dictionary for `\b \f \n \r \t \" \\ \/` & `\uXXXX` surrogate pairs.
     10. `quality_hardening` — Eliminate `ruff`/`bandit` findings, enforce strict RFC 8259 errors, clean type hints & docstrings.
   - `pick_strategy(stats: dict[str, StrategyStats], rng: random.Random, strategies: tuple[MutationStrategy, ...] = STRATEGIES, exploration_c: float = 1.2) -> MutationStrategy`:
     - Prefer untried strategies (`attempts == 0`) shuffled randomly via `rng` first.
     - Otherwise score each strategy via UCB1: `(total_reward / attempts) + exploration_c * math.sqrt(math.log(total_attempts) / attempts)` cleanly!
   - `build_mutation_prompt(spec: BreedSpec, target_rel_path: str, parent_summary: str, baseline_summary: str, hints: list[str] | None = None) -> str`:
     - Produces focused prompt instructing Tirion to read & optimize ONLY `target_rel_path` using strategy `spec.strategy` (`title`, `guidance`, `focus`), preserving 100% strict JSON compatibility, keeping complexity low, forbidding `git commit` & `BANNED_HINT`.
   - `build_crossover_prompt(spec: BreedSpec, target_rel_path: str, parent_a_summary: str, parent_b_summary: str, baseline_summary: str) -> str`:
     - Validates `spec.parent_b_code` is provided (truncated safely at 18,000 chars if huge), embeds Parent B's code, and instructs Tirion to combine Parent A (already in `target_rel_path`) and Parent B into a cleaner, faster hybrid without breaking RFC 8259 compliance or `BANNED_HINT`.
4. `src/darwin/breeder/selection.py`:
   - `select_tournament(survivors: list[EvaluationResult], k: int = 3, rng: random.Random | None = None) -> EvaluationResult`:
     - Raises `ValueError` if `survivors` empty or `k <= 0`.
     - Samples `min(k, len(survivors))` candidates cleanly and returns the one with highest `fitness.total`.
   - `select_parents(survivors: list[EvaluationResult], population_size: int, crossover_count: int = 2, tournament_k: int = 3, seed: int = 1337) -> list[tuple[EvaluationResult, EvaluationResult | None]]`:
     - Raises `ValueError` if `population_size <= 0` or `survivors` empty.
     - Computes `front = pareto_front(survivors)` and ranked list sorted descending by `fitness.total`.
     - Builds up to `min(crossover_count, population_size)` crossover pairs `(pa, pb)` when `len(survivors) >= 2` (using distinct parents preferring Pareto front diversity, picking `pb` distinct from `pa`).
     - Fills remaining slots up to `population_size` with `(parent, None)` starting with the highest-fitness elite (`ranked[0]`), then `select_tournament(...)`.
5. `tests/test_breeder_core.py`:
   - Test >= 10 unique strategies in `STRATEGIES`.
   - Test `pick_strategy` (untried strategies chosen first, then UCB1 favors higher average reward cleanly).
   - Test `build_mutation_prompt` (contains target path, strategy focus, hints, banned reminder, no-commit rule) and `build_crossover_prompt` (embeds Parent B code and raises `ValueError` if `parent_b_code is None`).
   - Test `select_tournament` (empty/invalid `k` errors, highest fitness selected) and `select_parents` (exact `population_size`, crossover pairs have distinct `variant_id`s, graceful behavior with 1 survivor, elite included).
6. Update `docs/tirion-ledger.md` concisely (also note `03k-fix-ci-async-tests` if missing and `04a-breeder-core`).
7. Run `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` and ensure 0 errors.
