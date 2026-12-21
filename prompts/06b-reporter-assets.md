# Phase 6B: Implement Offline HTML Report, Animated Tree GIF, Share Card PNG & CLI `report`

## MANDATORY FIRST STEP
Inspect `src/darwin/report/__init__.py`, `models.py`, `historian.py`, `markdown_report.py`, `src/darwin/arena/fitness.py`, `src/darwin/arena/sandbox.py`, `src/darwin/config.py`, and `src/darwin/cli.py` via `read_slice`.

## Rules
- NEVER run ANY `git` command (`git commit`, `git push`, `git checkout`, etc.).
- NEVER use `import subprocess`, `import random`, `# NOSONAR`, `# noqa`, `# nosec`, bare `except Exception`, or `@pytest.mark.asyncio`.
- Keep functions small (`complexipy` <= 10, zero duplicated logic, shallow nesting).
- All HTML/CSS/SVG/JS in `report.html` MUST be 100% self-contained & offline (ZERO external CDN `<script>`/`<link>`/font URLs, safe `html.escape(...)` on all dynamic text!).
- Verify Pillow/matplotlib/imageio usage works cleanly headless (`matplotlib.use("Agg")`).

## 0. Tiny 6A Polish (`historian.py`, `markdown_report.py`, `tests/test_report_historian.py`)
- In `src/darwin/report/historian.py`:
  - Replace `re.I` with `re.IGNORECASE`, remove unused `is_cheater`, replace bare `except Exception:` with `except (OSError, ValueError, RuntimeError):`.
  - Parse `"generation completed"` events into `generations[gen] = GenerationRecord(generation=gen, champion_id=payload.get("champion_id"), best_fitness=float(payload.get("best_fitness", 0.0)), best_speedup=float(payload.get("best_speedup", 1.0)), survivor_count=int(payload.get("survivor_count", 0)), killed_count=int(payload.get("killed_count", 0)))`.
  - Recompute `survivors` after updating `variants[champion.variant_id]` with `diff_snippet` & `diff_summary`!
- In `src/darwin/report/markdown_report.py`:
  - Move `HTTPSConnection` and `urlsplit` imports to module top, close connection cleanly in `finally`, wrap non-JSON message in `json.dumps({"text": message})` or keep raw JSON string.
  - Include `Throughput MB/s`, `Complexity`, `Integrity Chain`, `Crash Resumes`, `Generation Progression`, `Fossil Record`, `Hall of Cheaters`, and bounded `Champion Diff` excerpt in `render_markdown_report`.
- Expand `tests/test_report_historian.py` cleanly so `historian.py` & `markdown_report.py` reach >= 90% branch coverage (covering `annotate_diff_plain_english`, `load_git_diff_text`, `"generation completed"` parsing, `render_markdown_report`, `build_social_post_draft`, and `send_webhook_notification` with mocked `HTTPSConnection`).

## 1. Create `src/darwin/report/html_report.py`
- `render_lineage_svg(report: EvolutionReport) -> str`:
  - Builds a crisp inline `<svg>` evolutionary lineage graph across generations (`Ancestor` -> generation columns -> green alive nodes, gold champion halo, slate extinct fossils, crimson cheater markers, edges connecting parents -> children), using `html.escape` on all labels.
- `render_fitness_chart_svg(report: EvolutionReport) -> str`:
  - Builds a crisp inline `<svg>` chart plotting speedup (`Nx`) & fitness progression over generations (`Gen 0 Baseline` .. `Gen N Champion`).
- `render_html_report(report: EvolutionReport, champion_diff: str = "") -> str`:
  - Complete modern dark-themed single-file offline `report.html` embedding:
    - Hero stats grid (Champion Speedup, Throughput MB/s, Latency ms, Total Complexity drop, Crash Resumes Survived, Tamper-Evident Ledger Verified).
    - Interactive lineage SVG + Fitness chart SVG.
    - Survivor Lineage cards with Plain-English Diff Annotations + collapsible raw diff details.
    - Fossil Record section (extinct variants & why pruned).
    - Hall of Cheaters section (Predator catches & violation categories).
    - Lightweight inline `<script>` for interactive node filter buttons (`All`, `Survivors`, `Fossils`, `Cheaters`) + expandable diff toggles — NO external network calls!

## 2. Create `src/darwin/report/visuals.py`
Using `matplotlib` (`Agg` backend), `Pillow` (`PIL`), and `imageio.v3` (or `imageio.mimsave`):
- `generate_share_card(report: EvolutionReport, out_path: Path, allowed_root: Path) -> Path`:
  - Validates `out_path` via `resolve_safe_path(..., allowed_root)`.
  - Draws a crisp exact **`1200x630`** PNG dark-slate/emerald social share card displaying `DARWIN`, speedup badge (`{report.champion_speedup:.2f}x Faster`), latency (`{ms} -> {champ_ms}`), complexity delta (`{base_cx} -> {champ_cx}`), crash-recovery badge, and a clean embedded lineage sparkline!
- `generate_tree_growth_gif(report: EvolutionReport, out_path: Path, allowed_root: Path) -> Path`:
  - Validates `out_path` via `resolve_safe_path(..., allowed_root)`.
  - Renders clean frames (1 frame for baseline + 1 frame per generation + final champion hold frames, using `matplotlib` + `Agg` or `PIL.ImageDraw`) showing nodes & edges growing generation by generation + live speedup readout, and writes an animated GIF (`tree-growth.gif`) via `imageio`/`Pillow` cleanly (`duration` / `loop=0`). Handles empty/1-generation reports gracefully!

## 3. Add `write_all_report_artifacts(...)` & CLI `darwin report`
- In `src/darwin/report/exporter.py` (or clean helper exported from `darwin.report`):
  - `generate_run_report(run_dir: Path, repo_root: Path, baseline_path: Path, load_diffs: bool = True) -> dict[str, Path]`:
    - Loads baseline cleanly (`load_baseline`), builds `EvolutionReport`, loads champion diff cleanly, writes safely inside `run_dir`:
      - `report.md`
      - `report.html`
      - `social-post.txt`
      - `share-card.png` (`1200x630`)
      - `tree-growth.gif`
    - Returns dict of artifact paths.
- Export new report functions from `src/darwin/report/__init__.py` cleanly.
- Extend `src/darwin/cli.py` (`complexipy <= 10`):
  - Add `report --run-id <id> [--runs-dir runs] [--baseline runs/baseline.json] [--no-diffs]`: resolves paths safely under `Path.cwd()` via `resolve_safe_path`, invokes `generate_run_report(...)`, prints JSON map of generated file paths, returns `0` (`1` on missing file/error).

## 4. Create `tests/test_report_assets.py`
Test >= 90% branch coverage on `html_report.py`, `visuals.py`, `exporter.py`, and CLI `report`:
- Test `render_html_report`: verify valid HTML markers, zero external `http://`/`https://` `<script`/`<link` URLs, escapes `<script>` XSS in variant metadata cleanly, contains SVG lineage & Hall of Cheaters + Fossil Record sections.
- Test `generate_share_card`: open generated PNG via `PIL.Image.open` and assert `img.size == (1200, 630)` and `img.mode` valid!
- Test `generate_tree_growth_gif`: verify non-empty GIF header (`GIF89a` / `PIL.Image.open(path).is_animated` for multi-gen reports) AND works cleanly even with 0/1 generations.
- Test `generate_run_report` & CLI `main(["report", "--run-id", ...])` verifying all 5 artifact files written inside `runs/<id>/`.
- Run `ruff check --fix src tests && ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` and fix ANY error until ALL FOUR exit 0!
