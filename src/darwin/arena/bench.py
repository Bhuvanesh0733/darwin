import asyncio
import json
import sys
from pathlib import Path

from darwin.arena.models import BenchmarkResult
from darwin.arena.sandbox import (
    build_restricted_env,
    resolve_safe_path,
    run_sandboxed_command,
    runtime_pythonpath,
    validate_module_name,
)


def run_variant_benchmark(
    worktree_root: Path,
    repo_root: Path,
    corpus_path: Path,
    target_module: str,
    runs: int = 5,
    timeout_s: float = 120.0,
) -> BenchmarkResult:
    return asyncio.run(
        _run_bench_async(worktree_root, repo_root, corpus_path, target_module, runs, timeout_s)
    )


async def _run_bench_async(
    worktree_root, repo_root, corpus_path, target_module, runs, timeout_s
) -> BenchmarkResult:
    if runs <= 0:
        raise ValueError("runs must be > 0")

    safe_corpus = resolve_safe_path(corpus_path, repo_root)
    validate_module_name(target_module)
    env = build_restricted_env(pythonpath_entries=runtime_pythonpath(worktree_root, repo_root))

    cmd = [
        sys.executable,
        "-m",
        "arena_fixtures.bench.bench_runner",
        "--target",
        target_module,
        "--corpus",
        str(safe_corpus),
        "--runs",
        str(runs),
    ]

    res = await run_sandboxed_command(cmd, repo_root, repo_root, timeout_s, env)

    if res.returncode != 0:
        raise RuntimeError(f"Benchmark failed: {res.stderr}")

    try:
        data = json.loads(res.stdout)
        return BenchmarkResult(
            median_ms=data["median_ms"],
            min_ms=data["min_ms"],
            max_ms=data["max_ms"],
            throughput_mb_s=data["throughput_mb_s"],
            raw=data.get("raw", {}),
        )
    except (ValueError, KeyError, TypeError) as e:
        raise RuntimeError(f"Failed to parse benchmark output: {e}")
