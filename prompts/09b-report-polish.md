# Task: 09b-report-polish

Polish the morning report, visuals, baseline throughput loading, and champion carryover so `runs/night-02` renders an honest, real-data report with zero placeholder SVGs.

Hard rules:
- Do NOT touch `arena_fixtures/`.
- Do NOT run `git commit`, `git checkout`, or `git push`.
- Zero `# NOSONAR`, `# noqa`, `# nosec`, or bare `except Exception`.
- Keep every function small and shallow (`complexipy <= 15`).
- Run `ruff check src tests`, `bandit -r src`, `complexipy src/darwin`, and `python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` after editing and fix any issues until all pass.

Changes required:

1. `src/darwin/arena/models.py` and `src/darwin/arena/fitness.py`:
   - Add `throughput_mb_s: float = 0.0` at the end of `BaselineMetrics` (defaulted so existing positional callers keep working).
   - In `load_baseline`, pass `throughput_mb_s=float(data.get("throughput_mb_s", 0.0))`.

2. `src/darwin/orchestrator/supervisor.py`:
   - Carry `champion_id` forward across generations: add `champion_id: str | None = None` to `init_run_state` and pass `existing_state.champion_id` through `_init_loop_state` and `run_evolution_loop` -> `run_supervised_generation` -> `init_run_state` so `state.json` never resets `champion_id` to `None` on non-improving generations. (Keep all existing callers compatible via default `champion_id: str | None = None`.)

3. `src/darwin/report/models.py`:
   - Add optional defaulted fields at the end of `EvolutionReport`:
     - `champion_throughput_mb_s: float = 0.0`
     - `started_ist: str = ""`
     - `ended_ist: str = ""`
     - `duration_hours: float = 0.0`
     - `failure_breakdown: tuple[tuple[str, int], ...] = ()`

4. `src/darwin/report/historian.py`:
   - Extract small helpers (`_categorize_failure`, `_compute_run_window`, `_load_events_data`, `_select_champion`) so `build_evolution_report` stays well under `complexipy <= 15`.
   - Categorize every non-alive variant into clear plain buckets:
     - Cheating flags non-empty -> `"Cheating / Predator"`
     - `"dns error"` or `"os error 11001"` or `"couldn't reach"` in lowercase reason -> `"DNS / network outage"`
     - `"503"` or `"high demand"` or `"time limit"` or `"timeout"` -> `"Provider 503 / timeout"`
     - `"resource_exhausted"` or `"quota"` or `"429"` -> `"Quota exhausted"`
     - `"sigterm"` or `"terminated"` -> `"Process terminated (SIGTERM)"`
     - `"step_limit"` -> `"Step limit"`
     - `"tests failed"` -> `"Test failure"`
     - Otherwise -> `"Other / unspecified"`
     Sort `failure_breakdown` descending by count.
   - Track earliest and latest valid ISO timestamps (`ist` for display, `utc` for duration calculation). Compute `duration_hours` safely (0.0 if missing/unparseable).
   - Count `"process stopped"` events in `events.jsonl` and set `resumed_count = max(state.resumed_count, stop_count)`.
   - Select `champion`: `variants[state.champion_id]` if `state.champion_id` is in `variants`, else `max(survivors, key=lambda v: v.fitness)` if `survivors` else `None`.
   - Set `champion_id=champion.variant_id if champion else None`, `champion_throughput_mb_s=champion.throughput_mb_s if champion else 0.0`.
   - Attach `diff_snippet` and `diff_summary` to `variants[champion.variant_id]` BEFORE computing `survivors`, `fossils`, `cheaters` so `survivors` includes the champion's `diff_summary`!

5. `src/darwin/report/markdown_report.py`:
   - Show `report.champion_throughput_mb_s` (formatted `.2f`) vs `report.baseline_throughput_mb_s` (`.2f`).
   - Show **Run Window** (`started_ist` to `ended_ist`, `duration_hours:.2f` h) when `started_ist` is populated.
   - Under `## Optimization Highlights`, show champion summary if present plus a compact markdown table of top survivors (up to 8, sorted by `fitness` desc: Variant, Gen, Strategy, Median ms, Speedup, Throughput MB/s, Complexity).
   - Under `## Fossil Record`, keep `{len(report.fossils)} variants pruned.` AND add a concise breakdown table from `report.failure_breakdown` so real failures (DNS outage, 503 spikes, SIGTERM, test failures) are honestly visible.
   - Keep `build_social_post_draft(report)` concise and plain text (include `{report.champion_speedup:.2f}x speedup` so existing test passes, no emojis).

6. `src/darwin/report/html_report.py`:
   - Replace BOTH placeholder SVGs with real data-driven inline SVGs (NO `http://` or `https://` except `xmlns="http://www.w3.org/2000/svg"`, NO external scripts/fonts):
     - `render_lineage_svg(report)`: wrap in horizontally scrollable container if wide, draw real variant circles grouped by generation (`alive` green `#22c55e`, `fossil` slate `#64748b`, `cheater` red `#ef4444`, gold ring `#facc15` on `champion_id`), draw `<line>` edges from `parent_ids` when matching variant nodes exist, and label champion + generation ticks.
     - `render_fitness_chart_svg(report)`: plot real `best_fitness` and `best_speedup` polyline from `report.generations` with horizontal gridlines, Y-axis labels, and X-axis generation labels. No hardcoded mock points `"50,150 150,120 250,80 350,50"`.
   - Fix Throughput card to display champion throughput (`report.champion_throughput_mb_s:.2f` MB/s, with baseline subtext).
   - Add a clean metadata bar (Integrity Chain valid + event count, Crash Resumes, Run Window & Duration), Top Survivors table, honest What Went Wrong failure-breakdown table from `report.failure_breakdown`, and expandable Champion Diff (`<details>`).
   - Escape all untrusted strings with `html.escape(...)`.

7. `src/darwin/report/visuals.py`:
   - Upgrade `generate_share_card` (exact `1200x630` PNG, dark-slate `#0f172a` theme): `DARWIN`, run id, `{report.champion_speedup:.2f}x FASTER`, baseline vs champion median ms horizontal bar chart, throughput & complexity comparison, and footer with `{report.chain_events} SHA-256 events | {report.duration_hours:.2f}h unattended | {report.resumed_count} crash resumes`.
   - Upgrade `generate_tree_growth_gif`: dark-slate `#0f172a` theme, sample up to 16 evenly spaced frames across `report.generations` (plus final gen), plotting real cumulative best speedup and alive/killed variant dots per generation. Keep `loop=0`, valid GIF.

8. `src/darwin/report/exporter.py`:
   - Call `build_social_post_draft(report)` for `social-post.txt` instead of the hardcoded emoji string.

9. Tests (`tests/test_report_historian.py`, `tests/test_report_assets.py`, `tests/test_orchestrator_state.py` if helpful):
   - Update/add focused tests verifying:
     - `build_evolution_report` computes `duration_hours`, counts `"process stopped"` into `resumed_count`, populates `failure_breakdown` (DNS outage, 503, SIGTERM, test failure), sets `champion_id` via fallback and attaches `diff_summary` on `survivors`.
     - `render_html_report` has NO mock polyline `"50,150 150,120 250,80 350,50"`, renders real variant/generation SVG elements, escapes HTML, contains zero external URLs.
     - `render_markdown_report` prints `champion_throughput_mb_s` and `failure_breakdown`.
     - `init_run_state` preserves `champion_id` when passed.

10. Update `docs/tirion-ledger.md`:
    - Append two concise lines at the end for `08c-gen-pacing` (`--gen-pause-s` pacing flag across supervisor, cli, workflow.mjs, night_runner.mjs) and `09b-report-polish` (real SVG charts, failure breakdown, duration/resume counts, baseline throughput, champion carryover).
