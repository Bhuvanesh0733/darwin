# Phase 6C: Fix Ruff Imports, Add `markdown_report` Test & Update Ledger

NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`, or bare `except Exception`.

1. Run `ruff check --fix src tests` and fix any remaining `ruff check src tests` warnings in `src/darwin/report/` or `tests/test_report_*.py` until `ruff check src tests` exits 0!
2. Add crisp synchronous tests in `tests/test_report_historian.py` covering `render_markdown_report` (with survivors, fossils, cheaters, champion diff), `build_social_post_draft`, and `send_webhook_notification` (HTTPS validation + mocked `HTTPSConnection`) so `markdown_report.py` passes >= 85% coverage.
3. Append `- **2026-12-21**: 06b-reporter-assets: Offline HTML report, share card PNG (1200x630), tree-growth GIF, exporter, and darwin report CLI.` cleanly to `docs/tirion-ledger.md`.
4. Confirm ALL 4 pass with exit 0:
   `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`
