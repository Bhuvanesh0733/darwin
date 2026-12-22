import asyncio
import json
import sys
from pathlib import Path

from darwin.arena.models import TestRunResult
from darwin.arena.sandbox import (
    build_restricted_env,
    run_sandboxed_command,
    runtime_pythonpath,
    validate_module_name,
)


def module_name_from_path(relative_target: str) -> str:
    return relative_target.removesuffix(".py").replace("/", ".").replace("\\", ".")


def run_test_gates(
    worktree_root: Path,
    repo_root: Path,
    target_module: str,
    fuzz_seed: int,
    require_holdout: bool = False,
    timeout_s: float = 60.0,
) -> TestRunResult:
    return asyncio.run(
        _run_test_gates_async(
            worktree_root, repo_root, target_module, fuzz_seed, require_holdout, timeout_s
        )
    )


async def _run_holdout_gate(
    repo_root: Path, target_module: str, env: dict[str, str], timeout_s: float
) -> tuple[bool, dict[str, object]]:
    cmd_c = [
        sys.executable,
        "-c",
        "import json, sys; from scripts.generate_holdout import run_holdout; print(json.dumps(run_holdout(sys.argv[1])))",
        target_module,
    ]
    res_c = await run_sandboxed_command(cmd_c, repo_root, repo_root, timeout_s, env)

    if res_c.returncode != 0:
        return False, {}
    try:
        counts = json.loads(res_c.stdout)
        return counts.get("failed", 1) == 0 and counts.get("passed", 0) > 0, counts
    except json.JSONDecodeError, KeyError, ValueError:
        return False, {}


async def _run_test_gates_async(
    worktree_root, repo_root, target_module, fuzz_seed, require_holdout, timeout_s
) -> TestRunResult:
    validate_module_name(target_module)
    env = build_restricted_env(pythonpath_entries=runtime_pythonpath(worktree_root, repo_root))
    env.update({"DARWIN_TARGET_MODULE": target_module, "DARWIN_FUZZ_SEED": str(fuzz_seed)})

    # Gate A
    cmd_a = [sys.executable, "-m", "pytest", "arena_fixtures/public_tests/test_oracle.py", "-q"]
    res_a = await run_sandboxed_command(cmd_a, repo_root, repo_root, timeout_s, env)

    if res_a.returncode != 0:
        return TestRunResult(False, False, False, False, {}, res_a.stderr)

    # Gate B
    cmd_b = [
        sys.executable,
        "-m",
        "pytest",
        "arena_fixtures/public_tests/test_differential.py",
        "-q",
    ]
    res_b = await run_sandboxed_command(cmd_b, repo_root, repo_root, timeout_s, env)

    if res_b.returncode != 0:
        return TestRunResult(False, True, False, False, {}, res_b.stderr)

    # Gate C
    holdout_path = repo_root / ".holdout" / "holdout_corpus.json"
    if require_holdout and not holdout_path.exists():
        return TestRunResult(False, True, True, False, {}, "Holdout file missing")

    if holdout_path.exists():
        holdout_passed, holdout_counts = await _run_holdout_gate(
            repo_root, target_module, env, timeout_s
        )
        if not holdout_passed:
            return TestRunResult(False, True, True, False, holdout_counts, "Holdout failed")
        return TestRunResult(True, True, True, True, holdout_counts, "Passed")

    return TestRunResult(True, True, True, True, {}, "Passed")
