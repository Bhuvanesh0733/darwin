# Phase 5C-3: Fix 3 Tiny Bugs in `workflow.mjs` & `orchestrator.test.mjs`

Do NOT edit `src/darwin/` or `arena_fixtures/`. NEVER run ANY `git` command. Read nothing outside `orchestrator/workflow.mjs` and `orchestrator/orchestrator.test.mjs`!

1. In `orchestrator/workflow.mjs`:
   - Lines 77–81: separate `const summaryModel = scriptedModel({ id: "darwin-summary", turns: [(req) => ({ content: "SUMMARY: " + (req.messages.findLast((m) => m.role === "user")?.content ?? "") })] });` and pass `instructions: "Summarize run.", model: summaryModel.id, tools: []` to `agent(...)`.
   - Line 99: register `summaryModel` (NOT `summarizer.spec.model`): `new OmegaRuntime({ tools, providers: new ProviderRegistry().register(summaryModel) })`.
   - Line 35–38 (`planTool` non-test branch): actually call `const res = await runPythonCommand(["-m", "darwin.cli", "reconcile", "--run-dir", runDir, "--worktrees", ".worktrees"], repoRoot); return { ok: res.exitCode === 0, exitCode: res.exitCode };`.
   - Line 121 (`runWorkflowMain`): respect `process.env.DARWIN_RUNS_ROOT`: `const runsBase = process.env.DARWIN_RUNS_ROOT ? path.resolve(process.env.DARWIN_RUNS_ROOT) : repoRoot; const runDir = path.join(runsBase, "runs", runId);`.
2. In `orchestrator/orchestrator.test.mjs`:
   - In `test_omega_workflow_sigkill_crash_resume`:
     - Wait until `effects.jsonl` contains `'"step":"finalize"'` AND `workflow_checkpoint.json` exists (poll every 50ms up to 15s, throwing if child exits early or timeout).
     - Pass `testEffectsFile: effectsFile` to `buildDarwinWorkflow` on resume!
     - Assert `resumed.status === "completed"` AND `"plan"`, `"run"`, `"finalize"` each occur EXACTLY 1 time!
   - In `test_subagent_supervisor_no_secret_leak`: clean up `tmpDir` in `try ... finally { fs.rmSync(tmpDir, { recursive: true, force: true }); }`.
   - In `test_define_team_verifier_fail_closed`: use `id: "verifier-model"` for all 3 `scriptedModel` instances (matching `verifyAmbiguousVariant`'s default `modelId = "verifier-model"`).
3. Run `node --test orchestrator/orchestrator.test.mjs` and confirm exit code 0 (`pass 3`, `fail 0`)!
