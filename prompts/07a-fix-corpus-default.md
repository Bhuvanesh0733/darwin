# Phase 7A: Fix Default Benchmark Corpus Path & Forward `--corpus` in Omega

NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

1. In `src/darwin/cli.py`:
   - Change `--corpus` default from `Path(".holdout/corpus.json")` to `Path(".holdout/bench_corpus_20mb.json")`.
2. In `orchestrator/workflow.mjs`:
   - Accept & forward `corpus = ".holdout/bench_corpus_20mb.json"` (CLI `--corpus`) into `darwin.cli evolve --corpus <corpus>`.
3. In `orchestrator/night_runner.mjs`:
   - Forward `--corpus` cleanly when provided to `orchestrator/workflow.mjs`.
4. Verify `ruff check src tests && python -m pytest -p no:asyncio tests/test_cli.py && node --test orchestrator/orchestrator.test.mjs` exit 0!
