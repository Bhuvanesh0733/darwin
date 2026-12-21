import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

export async function runNightSupervisor(argv = process.argv.slice(2)) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith("--")) {
      const key = argv[i].replace(/^--/, "");
      const val = argv[i + 1] && !argv[i + 1].startsWith("--") ? argv[i + 1] : true;
      args[key] = val;
      if (val !== true) i++;
    }
  }

  const runId = args["run-id"] || "darwin_run";
  const repoRoot = process.cwd();
  const runDir = path.join(repoRoot, "runs", runId);
  fs.mkdirSync(runDir, { recursive: true });
  const logFile = path.join(runDir, "supervisor.log");
  const stateFile = path.join(runDir, "state.json");

  const logEvent = (msg) => {
    const line = JSON.stringify({ timestamp: new Date().toISOString(), message: msg }) + "\n";
    fs.appendFileSync(logFile, line);
  };

  const maxRestarts = Number(args["max-restarts"] ?? 5);
  const budgetHours = Number(args["budget-hours"] ?? 1.0);
  const startTime = Date.now();
  const budgetMs = budgetHours * 3600 * 1000;

  let attempt = 0;
  while (attempt < maxRestarts) {
    if (Date.now() - startTime > budgetMs) {
      logEvent("Budget hours exceeded");
      break;
    }

    // Check if completed
    if (fs.existsSync(stateFile)) {
      try {
        const state = JSON.parse(fs.readFileSync(stateFile, "utf8"));
        if (state.stage === "COMPLETED") {
          logEvent("Workflow completed successfully");
          return 0;
        }
      } catch {}
    }

    const ckptPath = path.join(runDir, "workflow_checkpoint.json");
    const childArgs = [
        "orchestrator/workflow.mjs", 
        "--run-id", runId,
        "--generations", String(args["generations"] || 1),
        "--population", String(args["population"] || 2),
        "--concurrency", String(args["concurrency"] || 1),
        "--budget-hours", String(args["budget-hours"] || 1.0),
        "--model", String(args["model"] || "gemini-3.1-flash-lite"),
        "--base-branch", String(args["base-branch"] || "ancestor"),
        "--corpus", String(args["corpus"] || ".holdout/bench_corpus_20mb.json"),
        "--gen-pause-s", String(args["gen-pause-s"] || 0)
    ];
    if (fs.existsSync(ckptPath)) {
      try {
        const ckpt = JSON.parse(fs.readFileSync(ckptPath, "utf8"));
        if (ckpt.checkpoint?.nextNodeIds?.length > 0) {
          childArgs.push("--resume");
        }
      } catch (e) {
        logEvent(`Failed to read checkpoint: ${e}`);
      }
    }

    logEvent(`Starting workflow attempt ${attempt + 1}`);
    const exitCode = await new Promise((resolve) => {
      const child = spawn(process.execPath, childArgs, { stdio: "inherit", env: process.env });
      child.on("close", (code) => resolve(code ?? 0));
    });

    if (exitCode === 0 && fs.existsSync(stateFile)) {
      try {
        const state = JSON.parse(fs.readFileSync(stateFile, "utf8"));
        if (state.stage === "COMPLETED") {
          logEvent("Workflow completed successfully");
          return 0;
        }
      } catch {}
    }

    logEvent("process stopped");
    logEvent("picked up again...");

    // Reconcile via python CLI
    if (fs.existsSync(stateFile) && JSON.parse(fs.readFileSync(stateFile, "utf8")).stage !== "COMPLETED") {
        const pythonCmd = process.platform === "win32" ? "python" : "python3";
        await new Promise((resolve) => {
          const p = spawn(pythonCmd, ["-m", "darwin.cli", "reconcile", "--run-dir", runDir, "--worktrees", ".worktrees"], { stdio: "ignore" });
          p.on("close", () => resolve());
        });
    }

    attempt++;
    const backoff = Math.min(60000, 3000 * Math.pow(2, attempt));
    await new Promise((r) => setTimeout(r, backoff));
  }

  return 1;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  runNightSupervisor().catch((err) => {
    console.error(err);
    process.exit(1);
  });
}
