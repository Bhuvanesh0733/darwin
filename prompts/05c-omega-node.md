# Phase 5C: Implement Omega Node.js Orchestration (`orchestrator/` + `omega.agent.json` + `scripts/`)

Use Node 22.18+ ESM (`"type": "module"`) and verified `@future-agi/omega-core@^1.4.2` / `@future-agi/omega-core/testing` APIs.
First inspect `package.json`, `src/darwin/cli.py` (lines 94–136 for exact CLI flags), and check exported types in `node_modules/@future-agi/omega-core` via `grep`/`read_slice` so every `@future-agi/omega-core` API call matches v1.4.2!
Do NOT edit `src/darwin/` or `arena_fixtures/`. NEVER run ANY `git` command (`git checkout`, `git commit`, `git push`, etc.). NEVER hardcode secrets or suppress warnings.

## 1. `omega.agent.json` (Repository Root)
Create clean Omega agent manifest declaring Darwin's team & workflow entrypoints (`name: "darwin"`, `version: "0.1.0"`, `workflow: "orchestrator/workflow.mjs"`, `agents`: `planner`, `breeder`, `verifier`, `historian`, referencing `AGENTS.md`).

## 2. `orchestrator/verifier.mjs`
Export clean helpers using `@future-agi/omega-core`:
- `ensureStoreKey()`: if `process.env.OMEGA_STORE_KEY` is unset, generates a 32-byte base64 key with `crypto.randomBytes(32).toString("base64")` into `process.env.OMEGA_STORE_KEY` (avoids Windows `fs.linkSync` `OMEGA_STORE_KEY_UNAVAILABLE`).
- `runSupervisedSubagent({ command, args = [], cwd, task, storePath, timeoutMs = 30000, extraEnv = {} })`:
  - Validates `cwd` & `storePath` exist/resolve safely under `cwd`, creates `LocalSandbox({ mode: "local", root: cwd, inheritEnv: false })`, `createShellSubagentProfile({ id, name, command, args, env: extraEnv, timeoutMs })`, `FileSubagentSessionStore(storePath)`, `SubagentSupervisor({ store })`.
  - Runs `supervisor.start(...)`, awaits `supervisor.wait(session.id)`, always calls `supervisor.dispose()` in `try ... finally`, returns `{ status, exitCode, stdout, stderr }`.
- `verifyAmbiguousVariant({ diffText, metricsSummary, modelProvider, modelId = "verifier-model" })`:
  - Uses `agent(...)`, `defineTeam({ name: "DarwinVerifierTeam", agents: [analyzer, verifier], handoff: "previous" })`, and `createOmega({ providers: [modelProvider], agents: [analyzer, verifier] })` calling `app.runWorkflow(team, prompt)`.
  - Parses JSON output `{ verdict: "alive" | "kill", reason: string }`.
  - **Fail-closed on ties/errors**: if output is invalid JSON, missing `"verdict"`, or `"verdict"` is neither `"alive"` nor `"kill"`, return `{ verdict: "kill", reason: "Fail-closed: invalid or ambiguous verifier response" }`.

## 3. `orchestrator/workflow.mjs`
Implement crash-safe Omega workflow using `AgentWorkflowRunner`, `defineWorkflow`, `inputStep`, `toolStep`, `agentStep`, `outputStep`, `ToolRegistry`, `OmegaRuntime`, and `scriptedModel` (for deterministic step summary when no external key needed):
- Clean helper `runPythonCommand(args, cwd)` using `spawn` (array args, no shell concatenation!) returning exit code & stdout.
- Builds workflow `buildDarwinWorkflow({ repoRoot, runDir, ckptPath, hangBeforeFinishForTest = false })`:
  - Step `plan_gen`: invokes tool `darwin_plan_or_reconcile` (atomic checkpoint before child launch).
  - Step `run_gen`: invokes tool `darwin_run_generation` (supports real `--run-id`, `--generations`, `--population`, `--concurrency`, `--model`, `--budget-hours`, and `--test-effects-file` / `--hang-step3` only when running controlled crash test!).
  - Step `summary`: `agentStep` formatting concise status summary cleanly.
  - Registers `onEvent` listener writing `workflow.checkpointed` atomically (`writeFileSync(ckptPath + ".tmp", ...)` + `renameSync`).
- Writes `path.join(runDir, "orchestrator.pid")` cleanly while active (`unlinkSync` in `finally`), supports `--resume` loading `ckptPath` and invoking `runner.resume(wf, { input: saved.checkpoint.state.input }, { checkpoint: saved.checkpoint })`.
- Guard CLI execution cleanly via `if (process.argv[1] === fileURLToPath(import.meta.url))` so `orchestrator.test.mjs` imports cleanly!

## 4. `orchestrator/night_runner.mjs`
Supervises `orchestrator/workflow.mjs` across unexpected crashes / `SIGKILL` / `taskkill`:
- Parses `--run-id`, `--generations`, `--population`, `--concurrency`, `--budget-hours`, `--model`, `--max-restarts`.
- Loops spawning `process.execPath orchestrator/workflow.mjs ... [--resume when checkpoint exists]`:
  - When child exits 0 AND `runs/<run_id>/state.json` has `stage === "COMPLETED"`, finishes cleanly (exit 0).
  - Otherwise calls Python `python -m darwin.cli reconcile --run-dir runs/<run_id> --worktrees .worktrees` (logging `"process stopped"` + `"picked up again..."` in `events.jsonl`), waits exponential backoff (`min(60000, 3000 * 2**attempt)`), and restarts with `--resume` until `budgetHours` or `maxRestarts` is hit!
- Exports `runNightSupervisor(...)` and guards CLI main cleanly with `fileURLToPath(import.meta.url)`.

## 5. `orchestrator/orchestrator.test.mjs`
Use Node built-in `node:test` and `node:assert/strict` + `@future-agi/omega-core/testing` (`scriptedModel`):
1. `test_omega_workflow_sigkill_crash_resume`: spawns real subprocess using `AgentWorkflowRunner` checkpointing, kills mid-step with `SIGKILL` after marker 2 (`effects.jsonl`), reloads checkpoint, runs `runner.resume(...)`, asserts step 1 & step 2 executed ONCE and step 3 finished (`resumed.status === "completed"`).
2. `test_subagent_supervisor_no_secret_leak`: sets `process.env.DARWIN_SECRET_CANARY = "topsecret"`, runs `runSupervisedSubagent` printing `process.env.DARWIN_SECRET_CANARY || "clean"`, asserts stdout is `"clean"`!
3. `test_define_team_verifier_fail_closed`: uses `scriptedModel` testing valid `"alive"`, valid `"kill"`, and malformed `"maybe?"` -> fail-closed `"kill"`!

## 6. `scripts/run_night.sh` & `scripts/pull_the_plug.sh`
- `scripts/run_night.sh`: POSIX bash script resolving repo root, setting `PYTHONPATH=src` if needed, generating `OMEGA_STORE_KEY` via Node `crypto.randomBytes(32).toString('base64')` if unset, launching `node orchestrator/night_runner.mjs "$@"`.
- `scripts/pull_the_plug.sh`: takes optional run ID (or picks most recent `runs/*/orchestrator.pid`), validates numeric PID, kills process tree hard (`taskkill //F //T //PID "$PID"` on MINGW/MSYS/CYGWIN or `kill -9 "$PID"` on Linux/macOS), prints clear message (`Killed orchestrator PID $PID`).

## 7. Ledger & Verification
- Update `docs/tirion-ledger.md` concisely (`05c-omega-node`).
- Run `node --test orchestrator/orchestrator.test.mjs` AND `ruff check src tests && python -m pytest -p no:asyncio --cov=darwin --cov-branch --cov-report=term-missing` and fix any errors until exit 0!
