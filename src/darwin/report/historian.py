import asyncio
import json
import re
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from darwin.arena.sandbox import resolve_safe_path
from darwin.breeder.worktree import find_git_executable, validate_branch_name
from darwin.orchestrator.ledger import verify_chain
from darwin.orchestrator.state import load_state
from darwin.report.models import EvolutionReport, GenerationRecord, VariantRecord


def annotate_diff_plain_english(diff_text: str, strategy: str = "") -> str:
    lines = diff_text.splitlines()
    additions = [l for l in lines if l.startswith("+") and not l.startswith("+++")]

    if any(re.search(r"index|find", l, re.IGNORECASE) for l in additions):
        return "Optimized scanning with index/find."
    if any(re.search(r"re\.", l) for l in additions):
        return "Used precompiled regex dispatch."
    if any(re.search(r"table|map", l, re.IGNORECASE) for l in additions):
        return "Used lookup table/map."

    return f"Optimized via {strategy or 'general improvement'} ({len(additions)} added lines)."


async def _run_git_diff(
    repo_root: Path, base_branch: str, target_branch: str, rel_path: str
) -> str:
    validate_branch_name(base_branch)
    validate_branch_name(target_branch)

    git_exe = find_git_executable()
    proc = await asyncio.create_subprocess_exec(
        git_exe,
        "-c",
        f"safe.directory={repo_root.as_posix()}",
        "diff",
        "--unified=3",
        f"{base_branch}..{target_branch}",
        "--",
        rel_path,
        cwd=str(repo_root),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, _ = await proc.communicate()
    return stdout.decode("utf-8", errors="replace")


def load_git_diff_text(repo_root: Path, base_branch: str, target_branch: str, rel_path: str) -> str:
    try:
        return asyncio.run(_run_git_diff(repo_root, base_branch, target_branch, rel_path))
    except OSError, ValueError, RuntimeError:
        return ""


def _categorize_failure(reason: str, cheating_flags: list[str]) -> str:
    if cheating_flags:
        return "Cheating / Predator"
    r = reason.lower()
    if any(x in r for x in ["dns error", "os error 11001", "couldn't reach"]):
        return "DNS / network outage"
    if any(x in r for x in ["503", "high demand", "time limit", "timeout"]):
        return "Provider 503 / timeout"
    if any(x in r for x in ["resource_exhausted", "quota", "429"]):
        return "Quota exhausted"
    if any(x in r for x in ["sigterm", "terminated"]):
        return "Process terminated (SIGTERM)"
    if "step_limit" in r:
        return "Step limit"
    if "tests failed" in r:
        return "Test failure"
    return "Other / unspecified"


def _compute_run_window(events: list[dict[str, Any]]) -> tuple[str, str, float]:
    ists = [e["ist"] for e in events if "ist" in e]
    utcs = [e["utc"] for e in events if "utc" in e]
    if not ists or not utcs:
        return "", "", 0.0

    start_ist, end_ist = ists[0], ists[-1]
    try:

        def parse_iso(s: str) -> datetime:
            return datetime.fromisoformat(s)

        start_dt = parse_iso(utcs[0])
        end_dt = parse_iso(utcs[-1])
        duration = (end_dt - start_dt).total_seconds() / 3600.0
        return start_ist, end_ist, max(0.0, duration)
    except ValueError, TypeError, IndexError:
        return start_ist, end_ist, 0.0


def _load_events_data(
    run_dir: Path,
) -> tuple[dict[str, VariantRecord], dict[int, GenerationRecord], int, list[dict[str, Any]]]:
    variants: dict[str, VariantRecord] = {}
    generations: dict[int, GenerationRecord] = {}
    stop_count = 0
    all_events: list[dict[str, Any]] = []

    events_path = run_dir / "events.jsonl"
    if not events_path.exists():
        return {}, {}, 0, []

    with open(events_path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            entry = json.loads(line)
            all_events.append(entry)
            if entry.get("event") == "process stopped":
                stop_count += 1
            elif entry.get("event") == "child judged":
                p = entry["payload"]
                vid = str(p["variant_id"])
                variants[vid] = VariantRecord(
                    variant_id=vid,
                    generation=int(p["generation"]),
                    parent_ids=[str(pid) for pid in p.get("parent_ids", [])],
                    strategy=str(p["strategy"]),
                    branch_name=str(p["branch_name"]),
                    alive=bool(p["alive"]),
                    killed_reason=str(p.get("killed_reason", "")),
                    cheating_flags=[str(f) for f in p.get("cheating_flags", [])],
                    fitness=float(p["fitness"]),
                    median_ms=float(p["median_ms"]),
                    throughput_mb_s=float(p["throughput_mb_s"]),
                    speedup=float(p["speedup"]),
                    complexity=int(p["complexity"]),
                    max_complexity=int(p["max_complexity"]),
                    diff_summary="",
                    diff_snippet="",
                )
            elif entry.get("event") == "generation completed":
                p = entry["payload"]
                gen = int(p["generation"])
                generations[gen] = GenerationRecord(
                    generation=gen,
                    champion_id=p.get("champion_id"),
                    best_fitness=float(p.get("best_fitness", 0.0)),
                    best_speedup=float(p.get("best_speedup", 1.0)),
                    survivor_count=int(p.get("survivor_count", 0)),
                    killed_count=int(p.get("killed_count", 0)),
                )
    return variants, generations, stop_count, all_events


def _select_champion(
    state: Any, variants: dict[str, VariantRecord], survivors: list[VariantRecord]
) -> VariantRecord | None:
    if state.champion_id and state.champion_id in variants:
        return variants[state.champion_id]
    if survivors:
        return max(survivors, key=lambda v: v.fitness)
    return None


def build_evolution_report(
    run_dir: Path,
    repo_root: Path,
    baseline: Any,
    allowed_runs_root: Path | None = None,
    load_diffs: bool = True,
) -> EvolutionReport:
    run_dir = (
        resolve_safe_path(run_dir, allowed_runs_root) if allowed_runs_root else run_dir.resolve()
    )
    state = load_state(run_dir / "state.json", run_dir)
    chain_valid, chain_events, _ = verify_chain(run_dir / "events.jsonl", run_dir)

    variants, generations, stop_count, all_events = _load_events_data(run_dir)
    start_ist, end_ist, duration_hours = _compute_run_window(all_events)
    resumed_count = max(state.resumed_count, stop_count)

    survivors = [v for v in variants.values() if v.alive]
    champion = _select_champion(state, variants, survivors)

    if load_diffs and champion:
        diff_text = load_git_diff_text(
            repo_root, state.base_branch, champion.branch_name, state.target_rel_path
        )
        variants[champion.variant_id] = replace(
            champion,
            diff_snippet=diff_text,
            diff_summary=annotate_diff_plain_english(diff_text, champion.strategy),
        )

    # Compute final collections
    survivors = [v for v in variants.values() if v.alive]
    fossils = [v for v in variants.values() if not v.alive and not v.cheating_flags]
    cheaters = [v for v in variants.values() if v.cheating_flags]

    fail_counts: dict[str, int] = {}
    for v in variants.values():
        if not v.alive:
            cat = _categorize_failure(v.killed_reason, v.cheating_flags)
            fail_counts[cat] = fail_counts.get(cat, 0) + 1
    failure_breakdown = tuple(sorted(fail_counts.items(), key=lambda x: x[1], reverse=True))

    return EvolutionReport(
        run_id=state.run_id,
        target_rel_path=state.target_rel_path,
        baseline_ms=float(baseline.median_ms),
        baseline_throughput_mb_s=getattr(baseline, "throughput_mb_s", 0.0),
        baseline_complexity=int(baseline.total_complexity),
        champion_id=champion.variant_id if champion else None,
        champion_branch=champion.branch_name if champion else None,
        champion_speedup=champion.speedup if champion else 0.0,
        champion_ms=champion.median_ms if champion else 0.0,
        champion_complexity=champion.complexity if champion else 0,
        total_generations=state.generation,
        resumed_count=resumed_count,
        chain_valid=chain_valid,
        chain_events=chain_events,
        variants=list(variants.values()),
        generations=list(generations.values()),
        survivors=survivors,
        fossils=fossils,
        cheaters=cheaters,
        champion_throughput_mb_s=champion.throughput_mb_s if champion else 0.0,
        started_ist=start_ist,
        ended_ist=end_ist,
        duration_hours=duration_hours,
        failure_breakdown=failure_breakdown,
    )
