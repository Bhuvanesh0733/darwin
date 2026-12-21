# Darwin

Darwin is an autonomous code evolution agent framework that mutates, benchmarks, tests, and refactors legacy Python codebases inside isolated worktrees. It tackles legacy targets such as `targets/tangled_json.py`, a 208-line legacy-style pure-Python JSON parser running at a median of `15,067.27 ms` on a 20 MB corpus (`1.27 MB/s`), with a total cognitive complexity of `96`, max function complexity of `43`, and 1 ruff issue (configurable in `darwin.toml`).

---

## Agents and Handoffs

- **Planner / Supervisor** (`src/darwin/orchestrator/supervisor.py`): Selects parent variants, tracks optimization plateaus with progressive hints, and persists `state.json` atomically after every completed child.
- **Breeder** (`src/darwin/breeder/`): Spawns headless `tirion` in isolated git worktrees (`.worktrees/<run-id>/<variant-id>`) restricted to edit-only tools (`read_slice`, `write_file`, `apply_patch`; `shell` denied) to produce mutations and crossovers.
- **Predator** (`src/darwin/predator/`): Screens out cheaters before benchmarking by checking AST bans, fixture tampering via CRLF-normalized SHA-256 hashes, hardcoded answers, escape hatches, and benchmark gaming.
- **Arena** (`src/darwin/arena/`): Runs public test suites, differential Hypothesis fuzzing, a frozen holdout suite (`.holdout/holdout_suite.py`), the 20 MB deterministic benchmark, `complexipy`, `ruff`, and `bandit`, computing final fitness and Pareto survival scores.
- **Verifier** (`orchestrator/verifier.mjs`): Uses Omega `defineTeam` (`analyzer` -> `verifier`) via `LocalSandbox({ inheritEnv: false })`; fails closed to `"kill"` on malformed or ambiguous responses.
- **Historian / Reporter** (`src/darwin/report/`): Reads `state.json`, verifies the SHA-256 hash-chained `events.jsonl`, diffs winning branches, and writes offline reports including `report.html`, `report.md`, `social-post.txt`, `share-card.png` (`1200x630`), and `tree-growth.gif`.

---

## How Tirion, Omega, and SonarQube Cloud Fit In

- **Tirion Code by Sonar**: Built this repository (every commit carries `Built-with: Tirion`, logged in `docs/tirion-ledger.md`) and runs headless inside each variant worktree as the Breeder agent.
- **Omega (`@future-agi/omega-core@1.4.2`)**: Runs the outer crash-safe workflow (`orchestrator/workflow.mjs`), writes atomic checkpoints on `workflow.checkpointed`, isolates shell subagents (`inheritEnv: false`), and drives the fail-closed `defineTeam` verifier.
- **SonarQube Cloud**: Runs on every push and PR via `.github/workflows/build.yml` (`ruff`, `gitleaks`, branch coverage XML, SonarCloud scan); `sonar-project.properties` tracks `Bhuvanesh0733_darwin`. Local Arena checks also enforce `complexipy`, `ruff`, and `bandit` per variant.

---

## Crash Recovery (Pull the Plug)

Darwin survives sudden crashes and process kills through multiple coordination layers:
1. Atomic `state.json` writes (`.tmp` + `os.fsync` + `os.replace`) after every child evaluation.
2. Append-only, SHA-256 hash-chained `events.jsonl` audit trail.
3. Omega checkpoint files (`workflow_checkpoint.json`).
4. `orchestrator/night_runner.mjs` restarts `workflow.mjs` on crash (verifying `nextNodeIds.length > 0` before `--resume`) and invokes `python -m darwin.cli reconcile`, which cleans up orphaned pending worktrees, logs `"process stopped"` and `"picked up again from generation G, child K of N"`, skips already-judged children, and continues evolution.

To simulate a crash and test recovery, run `scripts/pull_the_plug.sh <run-id>`, which terminates the process tree (`taskkill /F /T` on Windows Git Bash, `kill -9` on Linux/macOS).

---

## How to Run

### Setup
```bash
pip install --no-deps -e .
npm install
# Ensure Tirion auth is configured
```

### Tests and Static Checks
```bash
ruff check src tests
bandit -r src
complexipy src/darwin
python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing
node --test orchestrator/orchestrator.test.mjs
```

### Overnight Run
```bash
bash scripts/run_night.sh --run-id night-01 --generations 10 --population 4 --concurrency 1 --model gemini-3.5-flash-lite --budget-hours 7.5 --base-branch ancestor --corpus .holdout/bench_corpus_20mb.json --max-restarts 20
```

### Pull the Plug
```bash
bash scripts/pull_the_plug.sh night-01
```

### Verify Event Chain
```bash
python -m darwin.cli verify-chain --events runs/night-01/events.jsonl --root .
```

### Generate Morning Report
```bash
python -m darwin.cli report --run-id night-01
```

---

## What Went Wrong / Honest Caveats

- **Rate Limits & Quotas**: Google free-tier `gemini-3.1-flash-lite` 500 RPD quota exhaustion required switching models to `gemini-3.5-flash-lite`.
- **Transient Capacity**: 503 capacity spikes required adding `timeout_s=120, max_retries=1` to LLM calls.
- **Path Routing**: Early versions of `cli.py` mistakenly passed `arena_fixtures` as `artifacts_root`, which was corrected to store artifacts under `runs/<id>/artifacts`.
- **Sandbox Fallback**: Windows Tirion headless sandbox sessions emitted fallback warnings when running without full container virtualization.
- **Omega Tool Journals**: Omega's `OMEGA_WORKFLOW_TOOL_JOURNAL_ABSENT` caused interrupted steps to re-run on resume.

### Results
Verified test run `dry-01` achieved a `6.58x` speedup (`2290.36 ms` median time), reduced total complexity from `96` to `91`, verified a 25-event hash chain using `verify-chain`, and produced full reports in `runs/`. Consult `runs/` for detailed overnight run logs.

---

## AI Tools Used

- **Tirion Code by Sonar**: Exclusive code-authoring agent for building Darwin and driving the headless breeder inside variant worktrees.
- **Google Gemini** (`gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-flash-lite-latest`): Model backends called via Tirion.
- **Future AGI Omega** (`@future-agi/omega-core@1.4.2`): Workflow checkpointing, subagent supervision, and verifier team orchestration.
- **Antigravity**: Orchestrator used to delegate prompts to Tirion, run test suites, check CI logs, and review outputs without direct source edits.

---

## Repository Layout

```text
src/darwin/         # Core evolution engine (breeder, predator, arena, orchestrator, report)
orchestrator/       # Omega workflow scripts and verifiers
scripts/            # Execution runners and pull-the-plug scripts
arena_fixtures/     # Public test benchmarks and corpus
runs/               # Evolution run logs, artifacts, and reports
docs/tirion-ledger.md # Commit ledger built with Tirion
prompts/            # Phase prompts and specifications
```

---

## License

MIT
