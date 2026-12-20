# Phase 4A Fix: Real Selection Integration, Deterministic PRNG & Proper Coverage Imports

Call `read_slice` on `src/darwin/breeder/selection.py`, `src/darwin/breeder/strategies.py`, `tests/test_breeder_core.py`, and `docs/tirion-ledger.md` before modifying.
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`, or `import random`.

## 1. Rewrite `src/darwin/breeder/selection.py`
- Delete the local dummy `EvaluationResult` and `pareto_front` stubs and delete `# nosec B311` and `import random`.
- Import real `EvaluationResult` from `darwin.arena.models` and real `pareto_front` from `darwin.arena.fitness`.
- Implement a clean deterministic `SeededChooser` class using `hashlib.sha256` (`next_int(bound: int) -> int`, `choice(items)`, `sample(items, k)`) — zero Bandit B311 warnings, zero Sonar S2245 hotspots, 100% reproducible by `seed`. Also define a `Protocol` or duck type `Chooser` (`choice`, `sample`) so callers may pass `SeededChooser` or `secrets.SystemRandom()`.
- `select_tournament(survivors: list[EvaluationResult], k: int = 3, rng: SeededChooser | secrets.SystemRandom | None = None) -> EvaluationResult`:
  - Raises `ValueError` if `not survivors` or `k <= 0`.
  - Uses `rng or SeededChooser(1337)` to sample `min(k, len(survivors))` candidates and returns `max(candidates, key=lambda r: r.fitness.total)`.
- `select_parents(survivors: list[EvaluationResult], population_size: int, crossover_count: int = 2, tournament_k: int = 3, seed: int = 1337) -> list[tuple[EvaluationResult, EvaluationResult | None]]`:
  - Raises `ValueError` if `population_size <= 0` or `not survivors`.
  - Uses `rng = SeededChooser(seed)`.
  - Uses real `front = pareto_front(survivors)` (falling back to ranked survivors if `front` is empty) sorted descending by `r.fitness.total`, and `ranked = sorted(survivors, key=lambda r: r.fitness.total, reverse=True)`.
  - Creates up to `min(crossover_count, population_size)` crossover pairs `(pa, pb)` ONLY when `len(survivors) >= 2`: pick `pa` from `front` / `ranked`, pick `pb` from `[r for r in ranked if r.variant_id != pa.variant_id]` via `rng.choice(...)` or tournament so `pa.variant_id != pb.variant_id`.
  - When slots remain (`len(pairs) < population_size`): first add elite `(ranked[0], None)` if `ranked[0]` wasn't already added as solo, then fill remaining slots via `(select_tournament(survivors, tournament_k, rng), None)`.

## 2. Polish `src/darwin/breeder/strategies.py` & `src/darwin/breeder/__init__.py`
- Remove `import random` in `strategies.py` cleanly (`Chooser` / `SeededChooser | secrets.SystemRandom | None = None`; default to `SeededChooser(1337)` if `rng is None`).
- Guard `total_attempts = max(1, sum(s.attempts for s in stats.values()))` in `pick_strategy`.
- Enrich the `guidance` text on each of the 10 `STRATEGIES` slightly (2 sentences each, concrete Python 3.14 optimization advice) and export `SeededChooser` from `src/darwin/breeder/__init__.py`.

## 3. Rewrite `tests/test_breeder_core.py`
- CRITICAL: Import ONLY from `darwin.breeder...` (NEVER `from src.darwin...`, so pytest-cov records real coverage on `src/darwin/breeder/`!).
- Use a helper `_eval(vid, total, median_ms=10.0, cx=5, ruff=0)` constructing real `EvaluationResult`, `PredatorVerdict`, `BenchmarkResult`, `ComplexityResult`, `QualityResult`, `FitnessBreakdown`.
- Test:
  - All >= 10 unique `STRATEGIES` names; `pick_strategy` explores untried strategies first cleanly then picks high-reward via UCB1; deterministic replay with `SeededChooser(42)`.
  - `build_mutation_prompt` (including optional `hints`) and `build_crossover_prompt` (normal + truncation over 18k chars + missing `parent_b_code` ValueError).
  - `select_tournament` (empty/bad `k` raises `ValueError`, picks winner cleanly).
  - `select_parents` (errors on empty/0 size; distinct `(pa, pb)` crossover pairs when >= 2 survivors; single-survivor case produces `(s1, None)` cleanly; elite included).

## 4. Ledger & Verification
- Update `docs/tirion-ledger.md` concisely (`03k-fix-ci-async-tests`, `04a-breeder-core`, `04a2-fix-breeder-core`).
- Run `ruff check src tests && bandit -r src && complexipy src/darwin/breeder && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`. Ensure `src/darwin/breeder/*` coverage is >= 95% and ZERO `# nosec` / `NOSONAR` anywhere.
