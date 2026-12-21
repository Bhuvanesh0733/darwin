# Phase 9A: Rewrite `README.md` (Plain, Human-Written Engineering Doc)

NEVER run ANY `git` command. Read `package.json`, `darwin.toml`, `omega.agent.json`, and `runs/baseline.json` via `read_slice` first so every number and flag is exact.

Overwrite `README.md` in crisp, plain, practical developer prose.
**Voice rules (strict):**
- Sound like a solo developer explaining a real tool they built and debugged overnight.
- Short sentences. Concrete file paths, commands, and real numbers.
- NO emojis, NO marketing hype ("revolutionary", "seamless", "cutting-edge", "harness the power of", "dive in", "orchestrates with precision", "battle-tested"), NO fake perfection claims.

**Required sections (must satisfy the Night Shift hackathon rubric):**
1. **Title + 2-sentence pitch**: What Darwin is and the problem it attacks (`targets/tangled_json.py`, a 208-line legacy-style pure-Python JSON parser: `15,067.27 ms` median on a 20 MB corpus, `1.27 MB/s`, total cognitive complexity `96`, max function complexity `43`, 1 ruff issue; target is configurable in `darwin.toml`).
2. **Agents and handoffs** (plain table or concise bullets):
   - `Planner / Supervisor` (`src/darwin/orchestrator/supervisor.py`): picks parent variants, tracks plateaus with progressive hints, persists `state.json` atomically after every child.
   - `Breeder` (`src/darwin/breeder/`): spawns headless `tirion` in isolated git worktrees (`.worktrees/<run-id>/<variant-id>`) with edit-only tools (`read_slice`, `write_file`, `apply_patch`; `shell` denied) to produce mutations and crossovers.
   - `Predator` (`src/darwin/predator/`): kills cheaters before benchmarking (AST bans, fixture tampering via CRLF-normalized SHA-256 hashes, hardcoded answers, escape hatches, benchmark gaming).
   - `Arena` (`src/darwin/arena/`): runs public tests, differential Hypothesis fuzzing, frozen holdout suite (`.holdout/holdout_suite.py`), 20 MB deterministic benchmark, `complexipy`, `ruff`, and `bandit`, then scores fitness and Pareto survival.
   - `Verifier` (`orchestrator/verifier.mjs`): Omega `defineTeam` (`analyzer` -> `verifier`) using `LocalSandbox({ inheritEnv: false })`; fail-closed to `"kill"` on malformed or ambiguous responses.
   - `Historian / Reporter` (`src/darwin/report/`): reads `state.json`, verifies the SHA-256 hash-chained `events.jsonl`, diffs winning branches, and writes offline `report.html`, `report.md`, `social-post.txt`, `share-card.png` (`1200x630`), and `tree-growth.gif`.
3. **How Tirion, Omega, and SonarQube Cloud fit in**:
   - **Tirion Code by Sonar**: both built this repository (every commit carries `Built-with: Tirion`, logged in `docs/tirion-ledger.md`) and runs headless inside each variant worktree as the Breeder.
   - **Omega (`@future-agi/omega-core@1.4.2`)**: runs the outer crash-safe workflow (`orchestrator/workflow.mjs`), writes atomic checkpoints on `workflow.checkpointed`, isolates shell subagents (`inheritEnv: false`), and drives the fail-closed `defineTeam` verifier.
   - **SonarQube Cloud**: runs on every push/PR via `.github/workflows/build.yml` (`ruff`, `gitleaks`, branch coverage XML, SonarCloud scan); `sonar-project.properties` tracks `Bhuvanesh0733_darwin`. Local Arena pressure also enforces `complexipy`, `ruff`, and `bandit` per variant.
4. **Crash recovery (pull the plug)**:
   - Explain the exact sequence: atomic `state.json` (`.tmp` + `os.fsync` + `os.replace`) after every child; append-only SHA-256 hash-chained `events.jsonl`; Omega checkpoint files (`workflow_checkpoint.json`); `orchestrator/night_runner.mjs` restarts `workflow.mjs` on crash (checking `nextNodeIds.length > 0` before `--resume`) and calls `python -m darwin.cli reconcile`, which removes orphaned pending worktrees, logs `"process stopped"` and `"picked up again from generation G, child K of N"`, skips already-judged children, and continues.
   - Note how `scripts/pull_the_plug.sh <run-id>` kills the whole process tree (`taskkill /F /T` on Windows Git Bash, `kill -9` on Linux/macOS).
5. **How to run** (exact working copy-paste commands):
   - Setup (`pip install --no-deps -e .`, `npm install`, Tirion auth check)
   - Tests & checks (`ruff check src tests`, `bandit -r src`, `complexipy src/darwin`, `python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing`, `node --test orchestrator/orchestrator.test.mjs`)
   - Overnight run (`bash scripts/run_night.sh --run-id night-01 --generations 10 --population 4 --concurrency 1 --model gemini-3.5-flash-lite --budget-hours 7.5 --base-branch ancestor --corpus .holdout/bench_corpus_20mb.json --max-restarts 20`)
   - Pull the plug (`bash scripts/pull_the_plug.sh night-01`)
   - Verify chain (`python -m darwin.cli verify-chain --events runs/night-01/events.jsonl --root .`)
   - Generate morning report (`python -m darwin.cli report --run-id night-01`)
6. **What went wrong / honest caveats**:
   - Mention concrete real issues found while running: Google free-tier `gemini-3.1-flash-lite` 500 RPD quota exhaustion (switched to `gemini-3.5-flash-lite`), transient 503 capacity spikes (added `timeout_s=120, max_retries=1`), early `cli.py` passing `arena_fixtures` as `artifacts_root` (caught and moved to `runs/<id>/artifacts`), Windows Tirion headless sandbox fallback warning, and Omega's `OMEGA_WORKFLOW_TOOL_JOURNAL_ABSENT` re-running the interrupted step on resume.
   - Include a short **Results** note referencing verified `dry-01` (`6.58x`, `2290.36 ms`, complexity `96 -> 91`, `verify-chain` valid over 25 events) and pointing to `runs/` for the full overnight run log and report (leave no unverified final overnight claim).
7. **AI tools used** (required by hackathon rules):
   - **Tirion Code by Sonar**: exclusive code-authoring agent for building Darwin and headless breeder inside variant worktrees.
   - **Google Gemini** (`gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-flash-lite-latest`): model backends called via Tirion.
   - **Future AGI Omega** (`@future-agi/omega-core@1.4.2`): workflow checkpointing, subagent supervision, and verifier team orchestration.
   - **Antigravity**: orchestrator used to delegate prompts to Tirion, run test suites, check CI/logs, and review outputs (no direct source edits).
8. **Repository layout** (short clean tree: `src/darwin/`, `orchestrator/`, `scripts/`, `arena_fixtures/`, `runs/`, `docs/tirion-ledger.md`, `prompts/`).
9. **License**: MIT.
