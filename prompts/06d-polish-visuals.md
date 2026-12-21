# Phase 6D: Upgrade `html_report.py` & `visuals.py` to Demo-Grade Visuals

NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`, or bare `except Exception`.
Keep ALL functions `complexipy <= 10`, zero external CDN/URLs in HTML, escape all dynamic text via `html.escape`.

## 0. Preserve Global Best `champion_id` Across Generations
- In `src/darwin/orchestrator/supervisor.py` (`_finalize_generation`): when a generation has no survivor beating `best_fitness`, preserve `state.champion_id` instead of overwriting it with `None` (`champion_id = champion.variant_id if (champion and champ_fitness > best_fitness) else state.champion_id`)!
- In `src/darwin/report/historian.py` (`build_evolution_report`): if `state.champion_id` is `None` (or missing from `variants`) and `survivors` is non-empty, pick `max(survivors, key=lambda v: v.fitness)` as `champion` so the report always highlights the true best variant from the run!

## 1. Upgrade `src/darwin/report/html_report.py`
Replace placeholder rects with real data-driven inline SVGs & interactive offline UI (keeping exact function names `render_lineage_svg`, `render_fitness_chart_svg`, `render_html_report`):
- `render_lineage_svg(report)`:
  - Draws `Ancestor` node on column 0, then one column per generation (`1..max(total_generations, ...)`).
  - Draws curved/straight parent->child `<line>` edges (`stroke="#475569"`), colored circles (`#22c55e` alive, `#ef4444` cheater, `#64748b` fossil, gold outer ring `#facc15` on `champion_id`), labeled with `html.escape(variant_id)` & speedup (`{v.speedup:.2f}x`), plus `data-status="alive|fossil|cheater"` classes for JS filtering!
- `render_fitness_chart_svg(report)`:
  - Draws real axes, gridlines, and `<polyline>` + dots plotting `best_speedup` across `Gen 0 (1.0x)` .. `Gen N` from `report.generations` (falling back to champion speedup when `generations` is empty).
- `render_html_report(report, champion_diff="")`:
  - Modern dark-slate dashboard (`#0f172a` bg, `#1e293b` cards, emerald accents): hero KPI grid (`Champion Speedup`, `Latency ms`, `Throughput MB/s`, `Complexity Drop`, `Crash Resumes`, `Ledger Integrity`), interactive filter buttons (`All`, `Survivors`, `Fossils`, `Cheaters`) with tiny inline `<script>`, both SVGs, Survivor cards with plain-English `diff_summary`, Fossil Record table, Hall of Cheaters table (showing `cheating_flags`), and `<details>` expandable raw Champion diff. ZERO `http://`/`https://` `<script`/`<link` URLs!

## 2. Upgrade `src/darwin/report/visuals.py`
Use `matplotlib` (`Agg` backend) + `PIL` + `imageio.v3` (keeping exact function names `generate_share_card`, `generate_tree_growth_gif`):
- `generate_share_card(report, out_path, allowed_root)` -> exact **`1200x630`** PNG:
  - Render via `matplotlib` figure (`figsize=(12, 6.3), dpi=100`, `#0f172a` dark background) with bold `DARWIN` header, `{report.champion_speedup:.2f}x FASTER` emerald hero badge, `{baseline_ms:.0f}ms -> {champion_ms:.0f}ms` latency bar, `{baseline_complexity} -> {champion_complexity}` complexity badge, ledger/resume pill, and a crisp right-side speedup sparkline plot (`report.generations` or baseline->champion). Save PNG, assert exact `(1200, 630)`!
- `generate_tree_growth_gif(report, out_path, allowed_root)`:
  - Render frames via `matplotlib` (`figsize=(8, 4.5), dpi=100`, `Agg`, `fig.canvas.buffer_rgba()` -> `PIL.Image` RGB) showing nodes & edges appearing generation by generation (`Gen 0 Ancestor` -> `Gen 1` -> ... -> `Gen N` + 2 final hold frames highlighting champion in gold!), live title `DARWIN | Gen {g} | Best: {best:.2f}x`. Save looping animated GIF (`iio.imwrite(safe_out, frames, duration=700, loop=0)`). Close every figure (`plt.close(fig)`) to avoid leaks!

## 3. Update `tests/test_report_assets.py` & Verify
- Keep exact size `(1200, 630)`, animated GIF check, XSS escape & zero-external-URL checks; assert SVG `<circle` / `<polyline` and filter buttons exist!
- Run `ruff check --fix src tests && ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` and confirm exit 0!
