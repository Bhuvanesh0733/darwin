# Phase 4E: Fast Edit-Only Breeder (`--deny-tool shell`)

Call `read_slice` on `src/darwin/breeder/tirion_runner.py`, `src/darwin/breeder/strategies.py`, `tests/test_breeder_runner.py`, and `docs/tirion-ledger.md` first.
Do NOT run `git commit` or `git push`. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

1. In `src/darwin/breeder/tirion_runner.py`:
   - Add `allow_shell: bool = False` to `TirionConfig` (keep default `max_model_requests: int = 10`).
   - In `_build_tirion_args`: when `not tirion_cfg.allow_shell`, append `"--deny-tool", "shell"` so breeding mutants never waste turns or run arbitrary shell commands (Arena executes all tests & benchmarks deterministically).
2. In `src/darwin/breeder/strategies.py`:
   - Remove the unused `import sys` if no longer referenced, and extract shared instructions (no duplicated prompt block) telling the agent:
     - Call `read_slice` once on `<target_rel_path>`, rewrite `<target_rel_path>` cleanly with `write_file` (or `apply_patch`), keep `complexipy` <= 12 per function, and **stop immediately** — do NOT run shell, pytest, ruff, or git commands because Arena evaluates your file externally.
3. In `tests/test_breeder_runner.py`:
   - Assert `_build_tirion_args` includes `"--deny-tool", "shell"` when `allow_shell=False` and omits it when `allow_shell=True`.
4. Append `04e-fast-edit-breeder` to `docs/tirion-ledger.md`.
5. Run `ruff check src tests && bandit -r src && complexipy src/darwin && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` and verify exit 0.
