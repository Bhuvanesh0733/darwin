import crypto from "node:crypto";
import path from "node:path";
import {
  LocalSandbox,
  createShellSubagentProfile,
  FileSubagentSessionStore,
  SubagentSupervisor,
  agent,
  defineTeam,
  createOmega
} from "@future-agi/omega-core";

export function ensureStoreKey() {
  if (!process.env.OMEGA_STORE_KEY) {
    process.env.OMEGA_STORE_KEY = crypto.randomBytes(32).toString("base64");
  }
}

export async function runSupervisedSubagent({
  command,
  args = [],
  cwd,
  task = "Run subagent task",
  storePath,
  timeoutMs = 30000,
  extraEnv = {}
}) {
  ensureStoreKey();
  const resolvedCwd = path.resolve(cwd);
  const resolvedStorePath = path.resolve(storePath);

  const sandbox = new LocalSandbox({ mode: "local", root: resolvedCwd, inheritEnv: false });
  const profile = createShellSubagentProfile({
    id: "darwin_subagent",
    name: "Darwin Subagent",
    command,
    args,
    cwd: resolvedCwd,
    env: extraEnv,
    timeoutMs
  });
  const store = new FileSubagentSessionStore(resolvedStorePath);
  const supervisor = new SubagentSupervisor({ store });

  try {
    const started = await supervisor.start({
      profile,
      sandbox,
      cwd: resolvedCwd,
      task,
      timeoutMs
    });
    const record = await supervisor.wait(started.id);
    return {
      status: record.status,
      stdout: record.stdout ?? record.result?.stdout ?? "",
      stderr: record.stderr ?? record.result?.stderr ?? record.error ?? "",
      exitCode: record.exitCode ?? record.result?.exitCode ?? (record.status === "completed" ? 0 : 1)
    };
  } finally {
    supervisor.dispose();
  }
}

export async function verifyAmbiguousVariant({
  diffText,
  metricsSummary,
  modelProvider,
  modelId = "verifier-model"
}) {
  const analyzer = agent({
    id: "analyzer",
    name: "Code Analyzer",
    model: modelId,
    instructions: "Analyze the code diff and metrics summary for correctness and robustness."
  });

  const verifier = agent({
    id: "verifier",
    name: "Verdict Verifier",
    model: modelId,
    instructions: "Make a final decision. Output strict JSON with format {\"verdict\": \"alive\" | \"kill\", \"reason\": \"...\"}."
  });

  const team = defineTeam({
    name: "DarwinVerifierTeam",
    agents: [analyzer, verifier],
    handoff: "previous"
  });

  const app = createOmega({
    providers: [modelProvider],
    agents: [analyzer, verifier]
  });

  // The `team` orchestration is what causes double calls if not careful with the scripted model.
  // We need to match the actual turns the team executes:
  // Analyzer (turn 1) -> Verifier (turn 2)
  const prompt = `Analyze this variant:\nDiff:\n${diffText}\n\nMetrics:\n${JSON.stringify(metricsSummary, null, 2)}\n\nProvide JSON verdict {"verdict": "alive" | "kill", "reason": "..."}`;

  try {
    const res = await app.runWorkflow(team, prompt);
    const content = res?.output ?? res?.content ?? res;
    let text = typeof content === "string" ? content : JSON.stringify(content);
    
    // Try to parse JSON from response text (handling markdown code blocks if present)
    const jsonMatch = text.match(/\{[\s\S]*\}/);
    if (jsonMatch) {
      text = jsonMatch[0];
    }

    const parsed = JSON.parse(text);
    if (parsed && (parsed.verdict === "alive" || parsed.verdict === "kill") && typeof parsed.reason === "string") {
      return { verdict: parsed.verdict, reason: parsed.reason };
    }
    return { verdict: "kill", reason: "Fail-closed: invalid or ambiguous verifier response" };
  } catch (error) {
    return { verdict: "kill", reason: `Fail-closed: verifier error: ${error instanceof Error ? error.message : String(error)}` };
  }
}
