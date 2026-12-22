# Task: 09c-visual-fix

Tiny 4-file polish to fix the 2 failing tests, share-card footer overlap, plain-text social draft, and git diff safe.directory.

Hard rules:
- Do NOT touch `arena_fixtures/`.
- Do NOT run `git commit`, `git checkout`, or `git push`.
- Zero `# NOSONAR`, `# noqa`, `# nosec`, or bare `except Exception`.
- Batch all edits in parallel, then run `ruff check src tests`, `bandit -r src`, `complexipy src/darwin`, and `python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`.

Changes:
1. `src/darwin/report/visuals.py`:
   - In `generate_share_card`:
     - Set `chart_ax = fig.add_axes([0.15, 0.24, 0.68, 0.16])`.
     - Set `chart_ax.set_xlim(0, max(1.0, max(values) * 1.22))` and offset bar value text by `max(values) * 0.015`.
     - Move `Throughput` and `Complexity` text up to `y=0.46`.
     - Move `footer` to `y=0.04` with color `#94a3b8` so it never overlaps the chart X-axis ticks.
   - In `generate_tree_growth_gif`:
     - When `not gens`, render a single dark-slate (`#0f172a`) frame reading `f"{report.run_id}: no generations recorded"` and write it to `safe_out` with `iio.imwrite(safe_out, frames, duration=500, loop=0)` instead of returning early without creating a file.

2. `src/darwin/report/markdown_report.py`:
   - In `build_social_post_draft`, return plain text with no emoji:
     `f"Evolution run {report.run_id}: {report.baseline_ms:.0f}ms to {report.champion_ms:.0f}ms ({report.champion_speedup:.2f}x speedup), complexity {report.baseline_complexity} to {report.champion_complexity}."`

3. `src/darwin/report/historian.py`:
   - In `_run_git_diff`, pass `"-c", f"safe.directory={repo_root.as_posix()}"` before `"diff"` so diffs still load cleanly when git sees dubious ownership.

4. `tests/test_report_assets.py`:
   - Add one test passing non-empty `generations` and `variants` (including a parent/child link) into both `render_html_report` and `generate_tree_growth_gif` to confirm real SVG `<line>`/`<circle>` elements and multi-frame GIF output.

5. `docs/tirion-ledger.md`:
   - Append one line for `09c-visual-fix`.
