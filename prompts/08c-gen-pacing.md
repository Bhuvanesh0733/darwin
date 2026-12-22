# Phase 8C: Add Optional `--gen-pause-s` Pacing Flag (Keep Edits Minimal)

NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.
Read ONLY `src/darwin/orchestrator/supervisor.py` (lines 410–515), `src/darwin/cli.py` (lines 60–160), `orchestrator/workflow.mjs` (lines 40–65 and 130–160), and `orchestrator/night_runner.mjs` (lines 50–70).

1. In `src/darwin/orchestrator/supervisor.py` (`run_evolution_loop`):
   - Add optional keyword parameter `gen_pause_s: float = 0.0`.
   - At the end of each generation iteration (when `gen < max_generations` and `gen_pause_s > 0`), sleep `min(gen_pause_s, max(0.0, time_budget_hours * 3600 - (time.monotonic() - start_t)))` seconds (`if remaining > 0: time.sleep(...)`), printing `[darwin] cooling down {sleep_s:.0f}s before gen {gen + 1}` with `flush=True`. Keep `complexipy <= 15` (use a tiny helper `_cooldown_if_needed(...)`).
2. In `src/darwin/cli.py`:
   - Add `--gen-pause-s` (`type=float, default=0.0`) to `evolve` subparser and forward `gen_pause_s=args.gen_pause_s` to `run_evolution_loop(...)`.
3. In `orchestrator/workflow.mjs`:
   - Accept `genPauseS = 0` (CLI `--gen-pause-s`) and forward `"--gen-pause-s", String(genPauseS)` to `darwin.cli evolve`.
4. In `orchestrator/night_runner.mjs`:
   - Forward `"--gen-pause-s", String(args["gen-pause-s"] || 0)` to `orchestrator/workflow.mjs`.
5. Run `ruff check src tests && complexipy src/darwin/cli.py src/darwin/orchestrator/supervisor.py && python -m pytest -p no:asyncio tests/test_cli.py tests/test_supervisor.py && node --test orchestrator/orchestrator.test.mjs` and confirm exit 0!
