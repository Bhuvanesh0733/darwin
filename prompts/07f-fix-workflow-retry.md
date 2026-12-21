# Phase 7F: Fail Hard on Non-Zero `evolve` Exit & Guard Empty Checkpoint Resume

NEVER run ANY `git` command. NEVER use `# NOSONAR`, `# noqa`, `# nosec`.

1. In `orchestrator/workflow.mjs` (`runTool`):
   - After `runPythonCommand(...)`: if `res.exitCode !== 0`, `throw new Error(\`darwin evolve exited with code \${res.exitCode}\`);` so Omega NEVER marks a failed `run_gen` node as `succeeded` / checkpointed!
2. In `orchestrator/night_runner.mjs`:
   - Before appending `"--resume"`, verify `ckptPath` exists AND has remaining nodes (`JSON.parse(fs.readFileSync(ckptPath, "utf8")).checkpoint?.nextNodeIds?.length > 0`) inside a `try/catch`!
3. Run `node --test orchestrator/orchestrator.test.mjs` and confirm `pass 3, fail 0`!
