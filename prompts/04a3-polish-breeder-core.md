# Focused Polish: Fix `tests/test_breeder_core.py` Constructors & Ruff Auto-Fixes

Call `read_slice` first before patching any file. Do NOT run `git commit` or `git push`.

1. Fix `src/darwin/breeder/selection.py`:
   - In `select_parents` lines 56-63: track `elite_added = False` instead of checking `if len(pairs) == 0:` so when non-crossover slots are filled (`while len(pairs) < population_size:`), the first non-crossover slot is `(ranked[0], None)` and subsequent slots use `select_tournament(survivors, tournament_k, rng)`.
2. Fix `tests/test_breeder_core.py`:
   - Import `PredatorVerdict` from `darwin.predator.models` (NOT `darwin.arena.models`).
   - Fix `_eval(vid: str, total: float, ms: float = 10.0, cx: int = 5, ruff: int = 0) -> EvaluationResult` using the real dataclass constructors from `darwin.arena.models` (`BenchmarkResult(ms, ms, ms, 10.0, {})`, `ComplexityResult(cx, 2, 10, {})`, `QualityResult(ruff, 0, 0, None, "local", [])`, `FitnessBreakdown(total, 0.8, 0.8, 1.0, 1.0, True)`, `PredatorVerdict(True, None, [])`).
   - Add coverage for:
     - `SeededChooser`: empty `choice` -> `ValueError`, negative `k` in `sample` -> `ValueError`, `k > len(items)` returns `len(items)` items deterministically.
     - `pick_strategy`: when ALL 10 `STRATEGIES` have `attempts >= 1`, UCB1 picks highest reward strategy cleanly (`cursor_scanner` with high reward vs others low reward).
     - `build_mutation_prompt`: with `hints=["avoid copies"]`.
     - `build_crossover_prompt`: both `parent_b_code=None` (`ValueError`) and `len(parent_b_code) == 19000` (truncation `"...[truncated]"`).
     - `select_tournament` (`k <= 0` -> `ValueError`) and `select_parents` (`population_size=0` -> `ValueError`, `population_size=4, crossover_count=2` returns 2 distinct pairs + 2 solo slots).
3. Run `ruff check --fix src tests && ruff check src tests && bandit -r src && complexipy src/darwin/breeder && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` and fix any remaining lint/test errors until exit 0.
4. Append `04a3-polish-breeder-core` concisely to `docs/tirion-ledger.md`.
