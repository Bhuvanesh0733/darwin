# Phase 5C-2: Apply Exact Verified Omega 1.4.2 Fixes & Pass All 3 Node Tests

Do NOT edit `src/darwin/` or `arena_fixtures/`. NEVER run ANY `git` command. Do NOT explore `node_modules/` — use the EXACT verified `@future-agi/omega-core@1.4.2` signatures given below!

## 1. `orchestrator/verifier.mjs`
- Keep `ensureStoreKey()`.
- In `runSupervisedSubagent`: read `stdout: record.stdout ?? record.result?.stdout ?? ""`, `stderr: record.stderr ?? record.result?.stderr ?? record.error ?? ""`, `exitCode: record.exitCode ?? record.result?.exitCode ?? (record.status === "completed" ? 0 : 1)`.
- In `verifyAmbiguousVariant({ diffText, metricsSummary, modelProvider, modelId = "verifier-model" })`:
  - Call `const res = await app.runWorkflow(team, prompt);` (pass string `prompt`, NOT `{ input: prompt }`!).
  - Extract `const content = res?.output ?? res?.content ?? res;` safely, parse `{ verdict, reason }` JSON from text (handling fenced blocks via regex `/\{[\s\S]*\}/`), return `{ verdict: "kill", reason: "Fail-closed: invalid or ambiguous verifier response" }` on missing/invalid/ambiguous verdict or any thrown error.

## 2. `orchestrator/workflow.mjs`
Use the exact verified Omega 1.4.2 workflow API:
```js
import {
  AgentWorkflowRunner, OmegaRuntime, ProviderRegistry, ToolRegistry,
  agent, agentStep, defineWorkflow, inputStep, outputStep, tool, toolStep
} from "@future-agi/omega-core";
import { scriptedModel } from "@future-agi/omega-core/testing";
```
- Helper `runPythonCommand(args, cwd)` spawns `process.platform === "win32" ? "python" : "python3"` with array args (no shell).
- `buildDarwinWorkflow({ repoRoot, runDir, ckptPath, runId = "darwin_run", generations = 1, population = 2, concurrency = 1, model = "gemini-3.1-flash-lite", budgetHours = 1.0, baseBranch = "ancestor", testEffectsFile = null, hangBeforeFinishForTest = false })`:
  - Wrap tools with `tool({ name, description, inputSchema, execute })`.
  - Step 1 (`plan_gen`): calls `darwin_plan_or_reconcile` (if `testEffectsFile` is set, appends `{"step":"plan","runId":...}\n` instead of spawning python during unit crash test; otherwise runs `reconcile` only if `path.join(runDir, "state.json")` exists and is not `COMPLETED`, returning `{ ok: true, skippedOrCode }`).
  - Step 2 (`run_gen`): calls `darwin_run_generation` (if `testEffectsFile` is set, appends `{"step":"run","runId":...}\n` and skips python during crash test; otherwise runs `python -m darwin.cli evolve --run-id <runId> --generations <generations> --population <population> --concurrency <concurrency> --model <model> --budget-hours <budgetHours> --base-branch <baseBranch>`).
  - Step 3 (`finalize_step`): calls `darwin_finalize_marker` (if `testEffectsFile` is set, appends `{"step":"finalize","runId":...}\n`; if `hangBeforeFinishForTest` is true, waits with `await new Promise(() => setInterval(() => {}, 1000))`; else returns `{ ok: true }`).
  - Step 4 (`summary`): `agentStep("summary", summarizer, { input: "run={{nodes.run_gen.content.ok}}" })` using `scriptedModel({ id: "darwin-summary", turns: [(req) => ({ content: "SUMMARY: " + (req.messages.findLast((m) => m.role === "user")?.content ?? "") })] })`.
  - Workflow: `const wf = defineWorkflow({ id: "darwin-evolution", name: "Darwin Evolution", steps: [inputStep(), toolStep("plan_gen", planTool, { arguments: { runId: "{{input.runId}}" } }), toolStep("run_gen", runTool, { arguments: { runId: "{{input.runId}}" } }), toolStep("finalize_step", finTool, { arguments: { runId: "{{input.runId}}" } }), agentStep("summary", summarizer, { input: "ok={{nodes.run_gen.content.ok}}" }), outputStep("final", { inputFrom: "nodes.summary.content" })] }).workflow;`
  - Register tools with `const tools = new ToolRegistry(); for (const t of [planTool, runTool, finTool]) tools.register(t);`
  - `const runtime = new OmegaRuntime({ tools, providers: new ProviderRegistry().register(summaryModel) });`
  - `onEvent`: on `event.kind === "workflow.checkpointed"`, write atomically (`ckptPath + ".tmp"` -> `renameSync` -> `ckptPath`) as `JSON.stringify({ checkpoint: event.checkpoint })`.
  - `const runner = new AgentWorkflowRunner({ runtime, agents: [summarizer.spec], onEvent });`
  - Return `{ wf, runner }`.
- In CLI `runWorkflowMain()`:
  - Parse `--run-id`, `--generations`, `--population`, `--concurrency`, `--model`, `--budget-hours`, `--base-branch`, `--resume`, `--test-effects-file`, `--hang-for-test`.
  - Write `path.join(runDir, "orchestrator.pid")` while running (`unlinkSync` in `finally`).
  - If `--resume` and `ckptPath` exists: `const saved = JSON.parse(fs.readFileSync(ckptPath, "utf8")); result = await runner.resume(wf, { input: saved.checkpoint.state.input }, { checkpoint: saved.checkpoint });` else `result = await runner.run(wf, { input: { runId } });`.
  - CRITICAL: Write `path.join(runDir, "workflow_result.json")` — NEVER overwrite `state.json`!

## 3. `orchestrator/night_runner.mjs`
- Replace `eventsFile = path.join(runDir, "events.jsonl")` with `logFile = path.join(runDir, "supervisor.log")` so `events.jsonl` stays exclusively SHA-256 hash-chained by Python!
- Forward `--generations`, `--population`, `--concurrency`, `--budget-hours`, `--model`, `--base-branch` cleanly to `orchestrator/workflow.mjs`.
- Only call `python -m darwin.cli reconcile --run-dir <runDir> --worktrees .worktrees` when `state.json` exists AND `stage !== "COMPLETED"`.

## 4. `orchestrator/orchestrator.test.mjs`
Use `os.tmpdir()` (`fs.mkdtempSync(path.join(os.tmpdir(), "darwin-omega-"))`) cleaned in `try ... finally { fs.rmSync(dir, { recursive: true, force: true }); }`.
Implement ALL 3 tests:
1. `test_omega_workflow_sigkill_crash_resume`: spawns `node orchestrator/workflow.mjs --run-id crash-test --test-effects-file <effects> --hang-for-test` (or temp run dir via env `DARWIN_RUNS_ROOT` / passing `--run-dir` if supported — clean `runs/crash-test` in `finally` if using `runs/`), waits until `effects.jsonl` contains `"step":"finalize"`, sends `child.kill("SIGKILL")`, waits for exit, reloads `workflow_checkpoint.json`, calls `buildDarwinWorkflow({ ..., hangBeforeFinishForTest: false })` + `runner.resume(wf, { input: saved.checkpoint.state.input }, { checkpoint: saved.checkpoint })`, asserts `resumed.status === "completed"` AND `"plan"`, `"run"`, `"finalize"` each appear EXACTLY ONCE in `effects.jsonl`!
2. `test_subagent_supervisor_no_secret_leak`: keeps checking `DARWIN_SECRET_CANARY` never leaks into stdout (`storePath` inside `os.tmpdir()`!).
3. `test_define_team_verifier_fail_closed`: uses `scriptedModel({ id: "verifier-model", turns: [() => ({ content: "analysis" }), () => ({ content: '{"verdict":"alive","reason":"good"}' })] })` (2 turns per `defineTeam([analyzer, verifier])` call!) for `"alive"`, `"kill"`, and `"maybe?"` -> fail-closed `"kill"`.

## 5. `scripts/run_night.sh`
Change line 7 to `export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"`.

## 6. Clean & Verify
- Append clean `05c-omega-node` entry to `docs/tirion-ledger.md` if not already there.
- Run `node --test orchestrator/orchestrator.test.mjs` and confirm exit code 0 with `pass 3`, `fail 0`!
