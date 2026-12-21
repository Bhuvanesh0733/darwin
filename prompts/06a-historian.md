# Phase 6A: Implement Historian, Fossil Record, Hall of Cheaters & Markdown/Social Draft

## MANDATORY FIRST STEP
Inspect `src/darwin/orchestrator/models.py`, `src/darwin/orchestrator/state.py`, `src/darwin/orchestrator/ledger.py`, `src/darwin/arena/sandbox.py`, `src/darwin/arena/models.py`, `src/darwin/breeder/worktree.py`, and `src/darwin/config.py` via `read_slice`.

## Rules
- NEVER run ANY `git` command (`git commit`, `git push`, `git checkout`, etc.).
- NEVER use `import subprocess`, `import random`, `# NOSONAR`, `# noqa`, `# nosec`, bare `except Exception`, or `@pytest.mark.asyncio`.
- Validate ALL path arguments via `resolve_safe_path`. Use `asyncio.create_subprocess_exec` with validated branch names (`validate_branch_name`) when reading git diffs.
- Keep ALL functions <= 10 cognitive complexity (`complexipy src/darwin`), zero duplicated logic, shallow nesting.
- Note `events.jsonl` `"child judged"` events emit: `generation`, `variant_id`, `parent_ids`, `strategy`, `branch_name`, `alive`, `killed_reason`, `cheating_flags` (`list[str]`), `fitness`, `median_ms`, `throughput_mb_s`, `speedup`, `complexity`, `max_complexity`; `"generation completed"` emits: `generation`, `champion_id`, `best_fitness`, `best_speedup`, `survivor_count`, `killed_count`.

## 0. Tiny Complexity Split in `src/darwin/orchestrator/supervisor.py`
Extract `_build_child_judged_payload(state, spec, vid, strategy, branch_name, eval_res) -> dict[str, object]` out of `_run_pending_children` so `_run_pending_children` drops from `complexipy = 23` to `<= 8` (`complexipy src/darwin` MUST exit 0!).

## 1. Create `src/darwin/report/models.py`
Frozen dataclasses cleanly modeling:
- `VariantRecord`: `variant_id`, `generation`, `parent_ids` (`list[str]`), `strategy`, `branch_name`, `alive` (`bool`), `killed_reason` (`str`), `cheating_flags` (`list[str]`), `fitness` (`float`), `median_ms` (`float`), `throughput_mb_s` (`float`), `speedup` (`float`), `complexity` (`int`), `max_complexity` (`int`), `diff_summary` (`str`), `diff_snippet` (`str`).
- `GenerationRecord`: `generation`, `champion_id` (`str | None`), `best_fitness` (`float`), `best_speedup` (`float`), `survivor_count` (`int`), `killed_count` (`int`).
- `EvolutionReport`: `run_id`, `target_rel_path`, `baseline_ms`, `baseline_throughput_mb_s`, `baseline_complexity`, `champion_id`, `champion_branch`, `champion_speedup`, `champion_ms`, `champion_complexity`, `total_generations`, `resumed_count`, `chain_valid`, `chain_events`, `variants` (`list[VariantRecord]`), `generations` (`list[GenerationRecord]`), `survivors` (`list[VariantRecord]`), `fossils` (`list[VariantRecord]`), `cheaters` (`list[VariantRecord]`).

## 2. Create `src/darwin/report/historian.py`
Implement clean data extraction + plain-English diff annotations:
- `annotate_diff_plain_english(diff_text: str, strategy: str = "") -> str`:
  - Deterministically inspects real diff lines (`+` lines) to summarize concrete optimization techniques in crisp plain English (e.g., cursor-based `index`/`find` scanning, precompiled regex dispatch, escape lookup table, helper decomposition reducing cognitive complexity, avoidance of redundant allocations, generator/iterator streaming), falling back to concise line counts + strategy name when generic. Zero fabricated claims!
- `load_git_diff_text(repo_root: Path, base_branch: str, target_branch: str, rel_path: str) -> str`:
  - Validates branch names via `validate_branch_name` and runs `git diff --unified=3 <base> <target> -- <rel_path>` cleanly via `asyncio.create_subprocess_exec` (`find_git_executable`), returning bounded UTF-8 diff snippet cleanly (`""` on git failure).
- `build_evolution_report(run_dir: Path, repo_root: Path, baseline: BaselineMetrics, allowed_runs_root: Path | None = None, load_diffs: bool = True) -> EvolutionReport`:
  - Validates `run_dir` safely via `resolve_safe_path`.
  - Reads `state.json` (`load_state`), verifies & parses `events.jsonl` (`verify_chain` + JSONL entries for `"child judged"`, `"generation completed"`, `"process stopped"`, `"picked up again..."`), extracting per-variant metrics/reasons/lineage cleanly without duplicating dict-parsing helpers.
  - Classifies variants cleanly into `survivors` (alive), `cheaters` (killed with predator/cheat/violation flags), and `fossils` (killed non-cheating or superseded dead branches).
  - Computes champion diffs cleanly (only when `load_diffs=True`).

## 3. Create `src/darwin/report/markdown_report.py`
- `render_markdown_report(report: EvolutionReport, champion_diff: str = "") -> str`:
  - Crisp executive summary table (`Baseline` vs `Champion`: median ms, throughput MB/s, speedup, cognitive complexity, integrity chain verification, resumes survived), generation progression table, Lineage + Plain-English Optimization Highlights, Fossil Record (extinct branches), Hall of Cheaters (predator catches), and verified Champion diff excerpt.
- `build_social_post_draft(report: EvolutionReport) -> str`:
  - Generates a crisp, punchy hackathon/social post referencing ONLY verified metrics from `report` (speedup, baseline -> champion ms, complexity reduction, verified hash-chain / zero cheating, Built with Tirion & Omega).
- `send_webhook_notification(webhook_url: str, message: str) -> bool`:
  - Optional Slack/Discord webhook helper: parses URL with `urllib.parse.urlsplit`, strictly rejects non-`https` URLs (`ValueError`), sends JSON payload via `http.client.HTTPSConnection` (NO `urllib.request.urlopen` so Bandit `B310` stays clean!).

## 4. Create `src/darwin/report/__init__.py` & `tests/test_report_historian.py`
- Clean `__all__` exports.
- Thorough synchronous tests (`>= 90%` branch coverage across `models.py`, `historian.py`, `markdown_report.py`):
  - Test `annotate_diff_plain_english` across multiple optimization signatures + fallback.
  - Test `build_evolution_report` with multi-generation synthetic `state.json` + hash-chained `events.jsonl` including survivors, extinct fossils, predator-killed cheaters, and crash-resume count verification.
  - Test `load_git_diff_text` cleanly with mocked subprocess & branch validation rejection.
  - Test `render_markdown_report`, `build_social_post_draft` (assert real numbers only), and `send_webhook_notification` (HTTPS scheme validation + mocked `HTTPSConnection`).
- Update `docs/tirion-ledger.md` concisely (`06a-historian`), then verify ALL checks pass:
  `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`
