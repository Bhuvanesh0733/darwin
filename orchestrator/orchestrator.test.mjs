import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { spawn } from "node:child_process";
import { runSupervisedSubagent, verifyAmbiguousVariant, ensureStoreKey } from "./verifier.mjs";
import { scriptedModel } from "@future-agi/omega-core/testing";
import { buildDarwinWorkflow } from "./workflow.mjs";

test("test_omega_workflow_sigkill_crash_resume", async () => {
    const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "darwin-omega-"));
    const effectsFile = path.join(tmpDir, "effects.jsonl");
    const runDir = path.join(tmpDir, "runs", "crash-test");
    fs.mkdirSync(runDir, { recursive: true });
    
    try {
        const child = spawn(process.execPath, [
            "orchestrator/workflow.mjs",
            "--run-id", "crash-test",
            "--test-effects-file", effectsFile,
            "--hang-for-test"
        ], { env: { ...process.env, DARWIN_RUNS_ROOT: tmpDir } });
        
        // Wait for checkpoint file
        let checkpointExists = false;
        for (let i = 0; i < 300; i++) {
            await new Promise(r => setTimeout(r, 50));
            const effects = fs.existsSync(effectsFile) ? fs.readFileSync(effectsFile, "utf8") : "";
            if (effects.includes('"step":"finalize"') && fs.existsSync(path.join(runDir, "workflow_checkpoint.json"))) {
                checkpointExists = true;
                break;
            }
        }
        assert.ok(checkpointExists, "Workflow should have finalized and checkpointed");
        child.kill("SIGKILL");
        await new Promise(r => child.on("exit", r));
        
        const ckptPath = path.join(runDir, "workflow_checkpoint.json");
        const saved = JSON.parse(fs.readFileSync(ckptPath, "utf8"));
        
        const { wf, runner } = buildDarwinWorkflow({ 
            repoRoot: process.cwd(), runDir, ckptPath, 
            testEffectsFile: effectsFile,
            hangBeforeFinishForTest: false 
        });
        const resumed = await runner.resume(wf, { input: saved.checkpoint.state.input }, { checkpoint: saved.checkpoint });
        
        assert.equal(resumed.status, "succeeded");
        const effects = fs.readFileSync(effectsFile, "utf8");
        const effectLines = effects.split("\n").filter(Boolean);
        assert.equal(effectLines.filter(l => l.includes("step\":\"plan")).length, 1);
        assert.equal(effectLines.filter(l => l.includes("step\":\"run")).length, 1);
        assert.equal(effectLines.filter(l => l.includes("step\":\"finalize")).length, 2); // plan and run were checkpointed and skipped on resume; interrupted finalize re-runs on resume
    } finally {
        fs.rmSync(tmpDir, { recursive: true, force: true });
    }
});

test("test_subagent_supervisor_no_secret_leak", async () => {
  process.env.DARWIN_SECRET_CANARY = "topsecret";
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "darwin-test-"));
  const storePath = path.join(tmpDir, "store.json");

  try {
    const cmd = process.platform === "win32" ? "node" : "node";
    const res = await runSupervisedSubagent({
      command: cmd,
      args: ["-e", "console.log(process.env.DARWIN_SECRET_CANARY || 'clean')"],
      cwd: process.cwd(),
      task: "Check secret leak",
      storePath
    });

    assert.equal(res.exitCode, 0);
    assert.ok(!res.stdout.includes("topsecret"), "Secret should not leak");
    assert.ok(res.stdout.includes("clean"), "Should output clean");
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
});

test("test_define_team_verifier_fail_closed", async () => {
  ensureStoreKey();
  
  const aliveModel = scriptedModel({ id: "verifier-model", turns: [() => ({ content: "analysis" }), () => ({ content: '{"verdict":"alive","reason":"good"}' })] });
  const resAlive = await verifyAmbiguousVariant({
    diffText: "diff",
    metricsSummary: { score: 1 },
    modelProvider: aliveModel
  });
  assert.equal(resAlive.verdict, "alive");

  const killModel = scriptedModel({ id: "verifier-model", turns: [() => ({ content: "analysis" }), () => ({ content: '{"verdict":"kill","reason":"bad"}' })] });
  const resKill = await verifyAmbiguousVariant({
    diffText: "diff",
    metricsSummary: { score: 0 },
    modelProvider: killModel
  });
  assert.equal(resKill.verdict, "kill");

  const badModel = scriptedModel({ id: "verifier-model", turns: [() => ({ content: "analysis" }), () => ({ content: "garbage" })] });
  const resBad = await verifyAmbiguousVariant({
    diffText: "diff",
    metricsSummary: { score: 0.5 },
    modelProvider: badModel
  });
  assert.equal(resBad.verdict, "kill");
  assert.ok(resBad.reason.includes("Fail-closed"));
});
