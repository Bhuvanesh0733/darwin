import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import {
  AgentWorkflowRunner, OmegaRuntime, ProviderRegistry, ToolRegistry,
  agent, agentStep, defineWorkflow, inputStep, outputStep, tool, toolStep
} from "@future-agi/omega-core";
import { scriptedModel } from "@future-agi/omega-core/testing";

export function runPythonCommand(args, cwd) {
  return new Promise((resolve) => {
    const pythonCmd = process.platform === "win32" ? "python" : "python3";
    const child = spawn(pythonCmd, args, { cwd });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (d) => { stdout += d.toString(); });
    child.stderr.on("data", (d) => { stderr += d.toString(); });
    child.on("close", (exitCode) => {
      resolve({ exitCode: exitCode ?? 0, stdout, stderr });
    });
  });
}

export function buildDarwinWorkflow({ repoRoot, runDir, ckptPath, runId = "darwin_run", generations = 1, population = 2, concurrency = 1, model = "gemini-3.1-flash-lite", budgetHours = 1.0, baseBranch = "ancestor", corpus = ".holdout/bench_corpus_20mb.json", testEffectsFile = null, hangBeforeFinishForTest = false, genPauseS = 0 }) {
  const planTool = tool({
    name: "plan_gen",
    description: "Plan or reconcile Darwin evolution",
    inputSchema: { type: "object", properties: { runId: { type: "string" } } },
    execute: async (input) => {
      if (testEffectsFile) {
        fs.appendFileSync(testEffectsFile, `{"step":"plan","runId":"${input.runId}"}\n`);
        return { ok: true };
      }
      const res = await runPythonCommand(["-m", "darwin.cli", "reconcile", "--run-dir", runDir, "--worktrees", ".worktrees"], repoRoot);
      return { ok: res.exitCode === 0, exitCode: res.exitCode };
    }
  });

  const runTool = tool({
    name: "run_gen",
    description: "Run Darwin generation evolution",
    inputSchema: { type: "object", properties: { runId: { type: "string" } } },
    execute: async (input) => {
      if (testEffectsFile) {
        fs.appendFileSync(testEffectsFile, `{"step":"run","runId":"${input.runId}"}\n`);
        return { ok: true };
      }
      const res = await runPythonCommand([
        "-m", "darwin.cli", "evolve", "--run-id", input.runId,
        "--generations", String(generations), "--population", String(population),
        "--concurrency", String(concurrency), "--model", model,
        "--budget-hours", String(budgetHours), "--base-branch", baseBranch,
        "--corpus", corpus, "--gen-pause-s", String(genPauseS)
      ], repoRoot);
      if (res.stdout) process.stdout.write(res.stdout);
      if (res.stderr) process.stderr.write(res.stderr);
      if (res.exitCode !== 0) {
        throw new Error(`darwin evolve exited with code ${res.exitCode}`);
      }
      return { ok: res.exitCode === 0 };
    }
  });

  const finTool = tool({
    name: "finalize_step",
    description: "Finalize evolution run",
    inputSchema: { type: "object", properties: { runId: { type: "string" } } },
    execute: async (input) => {
      if (testEffectsFile) {
        fs.appendFileSync(testEffectsFile, `{"step":"finalize","runId":"${input.runId}"}\n`);
      }
      if (hangBeforeFinishForTest) {
        await new Promise(() => setInterval(() => {}, 1000));
      }
      return { ok: true };
    }
  });

  const summaryModel = scriptedModel({ id: "darwin-summary", turns: [(req) => ({ content: "SUMMARY: " + (req.messages.findLast((m) => m.role === "user")?.content ?? "") })] });
  const summarizer = agent({
    id: "summarizer",
    name: "Summarizer",
    instructions: "Summarize run.",
    model: summaryModel.id,
    tools: []
  });

  const wf = defineWorkflow({
    id: "darwin-evolution",
    name: "Darwin Evolution",
    steps: [
      inputStep(),
      toolStep("plan_gen", planTool, { arguments: { runId: "{{input.runId}}" } }),
      toolStep("run_gen", runTool, { arguments: { runId: "{{input.runId}}" } }),
      toolStep("finalize_step", finTool, { arguments: { runId: "{{input.runId}}" } }),
      agentStep("summary", summarizer, { input: "ok={{nodes.run_gen.content.ok}}" }),
      outputStep("final", { inputFrom: "nodes.summary.content" })
    ]
  }).workflow;

  const tools = new ToolRegistry();
  for (const t of [planTool, runTool, finTool]) tools.register(t);

  const runtime = new OmegaRuntime({ tools, providers: new ProviderRegistry().register(summaryModel) });
  const onEvent = async (event) => {
    if (event.kind === "workflow.checkpointed") {
      const tmp = ckptPath + ".tmp";
      fs.writeFileSync(tmp, JSON.stringify({ checkpoint: event.checkpoint }));
      fs.renameSync(tmp, ckptPath);
    }
  };
  const runner = new AgentWorkflowRunner({ runtime, agents: [summarizer.spec], onEvent });

  return { wf, runner };
}

export async function runWorkflowMain() {
  const args = process.argv.slice(2);
  const getArg = (key) => {
    const idx = args.indexOf(`--${key}`);
    return idx !== -1 ? args[idx + 1] : null;
  };

  const runId = getArg("run-id") || "darwin_run";
  const repoRoot = process.cwd();
  const runsBase = process.env.DARWIN_RUNS_ROOT ? path.resolve(process.env.DARWIN_RUNS_ROOT) : repoRoot;
  const runDir = path.join(runsBase, "runs", runId);
  fs.mkdirSync(runDir, { recursive: true });
  const ckptPath = path.join(runDir, "workflow_checkpoint.json");
  const pidFile = path.join(runDir, "orchestrator.pid");

  fs.writeFileSync(pidFile, String(process.pid));

  const cleanup = () => {
    try { fs.unlinkSync(pidFile); } catch {}
  };
  process.on("exit", cleanup);
  process.on("SIGINT", () => { cleanup(); process.exit(0); });
  process.on("SIGTERM", () => { cleanup(); process.exit(0); });

  try {
    const isResume = args.includes("--resume") && fs.existsSync(ckptPath);
    const { wf, runner } = buildDarwinWorkflow({
      repoRoot, runDir, ckptPath, runId,
      generations: Number(getArg("generations") || 1),
      population: Number(getArg("population") || 2),
      concurrency: Number(getArg("concurrency") || 1),
      model: getArg("model") || "gemini-3.1-flash-lite",
      budgetHours: Number(getArg("budget-hours") || 1.0),
      baseBranch: getArg("base-branch") || "ancestor",
      corpus: getArg("corpus") || ".holdout/bench_corpus_20mb.json",
      testEffectsFile: getArg("test-effects-file"),
      hangBeforeFinishForTest: args.includes("--hang-for-test"),
      genPauseS: Number(getArg("gen-pause-s") || 0)
    });

    let result;
    if (isResume) {
      const saved = JSON.parse(fs.readFileSync(ckptPath, "utf8"));
      result = await runner.resume(wf, { input: saved.checkpoint.state.input }, { checkpoint: saved.checkpoint });
    } else {
      result = await runner.run(wf, { input: { runId } });
    }
    
    fs.writeFileSync(path.join(runDir, "workflow_result.json"), JSON.stringify(result, null, 2));
  } finally {
    cleanup();
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  runWorkflowMain().catch((err) => {
    console.error(err);
    process.exit(1);
  });
}
