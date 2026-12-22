import asyncio
import json
import os
import shutil
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from darwin.arena.sandbox import (
    build_restricted_env,
    resolve_safe_path,
    run_sandboxed_command,
)
from darwin.breeder.models import BreedResult, BreedSpec


def _build_tirion_args(
    exe: Path, spec: BreedSpec, tirion_cfg: TirionConfig, prompt_file: Path, res_file: Path
) -> list[str]:
    args = [
        str(exe),
        "-C",
        str(spec.worktree_path),
        "--build-provider-profile",
        tirion_cfg.provider_profile,
        "--build-base-model",
        tirion_cfg.base_model,
        "--no-subagents",
        "--no-memory-auto-save",
        "--prompt-permission-mode",
        "auto-approve-ask",
        "--format",
        "result-json",
        "--result-file",
        str(res_file),
        "--max-model-requests",
        str(tirion_cfg.max_model_requests),
        "--timeout",
        str(tirion_cfg.timeout_s),
        "-p",
        f"@{prompt_file}",
    ]
    if not tirion_cfg.allow_shell:
        args.extend(
            [
                "--allow-tool",
                "read_slice",
                "--allow-tool",
                "write_file",
                "--allow-tool",
                "apply_patch",
                "--deny-tool",
                "shell",
            ]
        )
    return args


def _safe_parse_result(res_file: Path, artifacts_root: Path) -> dict[str, object]:
    try:
        return parse_result_json(res_file, artifacts_root)
    except FileNotFoundError, json.JSONDecodeError:
        return {}


TIRION_EXTRA_ENV_KEYS = (
    "USERPROFILE",
    "HOME",
    "HOMEDRIVE",
    "HOMEPATH",
    "APPDATA",
    "LOCALAPPDATA",
    "TIRION_HOME",
)


@dataclass(frozen=True)
class TirionConfig:
    provider_profile: str = "google"
    base_model: str = "gemini-3.1-flash-lite"
    timeout_s: int = 180
    max_model_requests: int = 20
    max_retries: int = 3
    backoff_base_s: float = 15.0
    backoff_max_s: float = 65.0
    allow_shell: bool = False


def find_tirion_executable() -> Path:
    exe = shutil.which("tirion")
    if exe:
        return Path(exe)

    path = Path.home() / "AppData" / "Local" / "Programs" / "tirion" / "tirion.exe"
    if path.exists():
        return path

    raise FileNotFoundError("tirion executable not found")


def build_tirion_env(extra_env: dict[str, str] | None = None) -> dict[str, str]:
    env = {k: os.environ[k] for k in TIRION_EXTRA_ENV_KEYS if k in os.environ}
    if extra_env:
        env.update(extra_env)

    current_path = env.get("PATH", os.environ.get("PATH", ""))
    new_paths = [str(Path(sys.executable).parent), str(Path(sys.executable).parent / "Scripts")]
    env["PATH"] = os.pathsep.join(new_paths + [current_path])

    if "DARWIN_TARGET_MODULE" in os.environ:
        env.setdefault("DARWIN_TARGET_MODULE", os.environ["DARWIN_TARGET_MODULE"])

    return build_restricted_env(extra_env=env)


def is_retryable_failure(returncode: int, stderr: str, error_text: str | None = None) -> bool:
    if returncode == 75:
        return True
    text = (stderr + (error_text or "")).lower()
    for token in (
        "rate limit",
        "resource_exhausted",
        "429",
        "high demand",
        "503",
        "connection lost",
    ):
        if token in text:
            return True
    return False


def parse_result_json(result_file: Path, allowed_root: Path) -> dict[str, object]:
    safe_file = resolve_safe_path(result_file, allowed_root)
    with open(safe_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    outcome = data.get("outcome") or {}
    usage = data.get("usage") or {}
    turn = usage.get("turn") or {}

    res = {
        "session_id": data.get("session_id"),
        "status": outcome.get("status") or data.get("status"),
        "reason": outcome.get("reason"),
        "input_tokens": int(turn.get("input_tokens", data.get("input_tokens", 0)) or 0),
        "output_tokens": int(turn.get("output_tokens", data.get("output_tokens", 0)) or 0),
        "cost_usd": float(
            turn.get("estimated_usd_micros", data.get("estimated_usd_micros", 0)) or 0
        )
        / 1_000_000,
        "error": data.get("error"),
    }
    return res


async def run_tirion_mutation_async(
    spec: BreedSpec,
    prompt_text: str,
    artifacts_root: Path,
    tirion_cfg: TirionConfig,
    extra_env: dict[str, str] | None = None,
    sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> BreedResult:
    exe = find_tirion_executable()
    prompt_file = resolve_safe_path(artifacts_root / f"prompt-{spec.variant_id}.md", artifacts_root)
    res_file = resolve_safe_path(artifacts_root / f"res-{spec.variant_id}.json", artifacts_root)

    artifacts_root.mkdir(parents=True, exist_ok=True)
    prompt_file.write_text(prompt_text, encoding="utf-8")

    args = _build_tirion_args(exe, spec, tirion_cfg, prompt_file, res_file)

    attempt = 0
    while True:
        res = await run_sandboxed_command(
            args,
            spec.worktree_path,
            spec.worktree_path,
            timeout_s=float(tirion_cfg.timeout_s) + 30.0,
            env=build_tirion_env(extra_env),
        )

        error_text = None
        if res.returncode != 0:
            parsed = _safe_parse_result(res_file, artifacts_root)
            error_text = str(parsed.get("error", ""))

        if res.returncode == 0:
            parsed = _safe_parse_result(res_file, artifacts_root)
            return BreedResult(
                spec=spec,
                success=True,
                session_id=str(parsed.get("session_id") or ""),
                duration_s=res.duration_ms / 1000,
                input_tokens=int(parsed.get("input_tokens", 0) or 0),
                output_tokens=int(parsed.get("output_tokens", 0) or 0),
                cost_usd=float(parsed.get("cost_usd", 0) or 0),
                changed_files=[],
            )

        if (
            is_retryable_failure(res.returncode, res.stderr, error_text)
            and attempt < tirion_cfg.max_retries
        ):
            attempt += 1
            delay = min(tirion_cfg.backoff_max_s, tirion_cfg.backoff_base_s * (2**attempt))
            await sleep_fn(delay)
            continue

        return BreedResult(
            spec=spec,
            success=False,
            session_id=None,
            duration_s=res.duration_ms / 1000,
            input_tokens=0,
            output_tokens=0,
            cost_usd=0.0,
            changed_files=[],
            error=str(
                parsed.get("error")
                or parsed.get("reason")
                or res.stderr
                or f"exit {res.returncode}"
            ),
        )


def run_tirion_mutation(
    spec: BreedSpec, prompt_text: str, artifacts_root: Path, tirion_cfg: TirionConfig
) -> BreedResult:
    return asyncio.run(run_tirion_mutation_async(spec, prompt_text, artifacts_root, tirion_cfg))


def check_vortex_status(repo_root: Path) -> dict[str, object] | None:
    try:
        exe = find_tirion_executable()
        res = asyncio.run(
            run_sandboxed_command(
                [str(exe), "vortex", "status", "--json"],
                repo_root,
                repo_root,
                15.0,
                build_tirion_env(),
            )
        )
        if res.returncode == 0:
            return json.loads(res.stdout)
    except FileNotFoundError, OSError, ValueError, json.JSONDecodeError:
        return None
