import asyncio
import json
import re
from dataclasses import replace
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


async def _run_git_diff(repo_root: Path, base_branch: str, target_branch: str, rel_path: str) -> str:
    validate_branch_name(base_branch)
    validate_branch_name(target_branch)
    
    git_exe = find_git_executable()
    proc = await asyncio.create_subprocess_exec(
        git_exe, "diff", "--unified=3", f"{base_branch}..{target_branch}", "--", rel_path,
        cwd=str(repo_root),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    stdout, _ = await proc.communicate()
    return stdout.decode("utf-8", errors="replace")


def load_git_diff_text(repo_root: Path, base_branch: str, target_branch: str, rel_path: str) -> str:
    try:
        return asyncio.run(_run_git_diff(repo_root, base_branch, target_branch, rel_path))
    except (OSError, ValueError, RuntimeError):
        return ""


def build_evolution_report(run_dir: Path, repo_root: Path, baseline: Any, allowed_runs_root: Path | None = None, load_diffs: bool = True) -> EvolutionReport:
    run_dir = resolve_safe_path(run_dir, allowed_runs_root) if allowed_runs_root else run_dir.resolve()
    
    state = load_state(run_dir / "state.json", run_dir)
    chain_valid, chain_events, _ = verify_chain(run_dir / "events.jsonl", run_dir)
    
    variants: dict[str, VariantRecord] = {}
    generations: dict[int, GenerationRecord] = {}
    
    with open(run_dir / "events.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            entry = json.loads(line)
            if entry["event"] == "child judged":
                payload = entry["payload"]
                vid = str(payload["variant_id"])
                
                variants[vid] = VariantRecord(
                    variant_id=vid,
                    generation=int(payload["generation"]),
                    parent_ids=[str(p) for p in payload.get("parent_ids", [])],
                    strategy=str(payload["strategy"]),
                    branch_name=str(payload["branch_name"]),
                    alive=bool(payload["alive"]),
                    killed_reason=str(payload.get("killed_reason", "")),
                    cheating_flags=[str(f) for f in payload.get("cheating_flags", [])],
                    fitness=float(payload["fitness"]),
                    median_ms=float(payload["median_ms"]),
                    throughput_mb_s=float(payload["throughput_mb_s"]),
                    speedup=float(payload["speedup"]),
                    complexity=int(payload["complexity"]),
                    max_complexity=int(payload["max_complexity"]),
                    diff_summary="",
                    diff_snippet="",
                )
            elif entry["event"] == "generation completed":
                payload = entry["payload"]
                gen = int(payload["generation"])
                generations[gen] = GenerationRecord(
                    generation=gen,
                    champion_id=payload.get("champion_id"),
                    best_fitness=float(payload.get("best_fitness", 0.0)),
                    best_speedup=float(payload.get("best_speedup", 1.0)),
                    survivor_count=int(payload.get("survivor_count", 0)),
                    killed_count=int(payload.get("killed_count", 0)),
                )
    
    survivors = [v for v in variants.values() if v.alive]
    fossils = [v for v in variants.values() if not v.alive and not v.cheating_flags]
    cheaters = [v for v in variants.values() if v.cheating_flags]
    
    champion = None
    if state.champion_id and state.champion_id in variants:
        champion = variants[state.champion_id]
    elif survivors:
        champion = max(survivors, key=lambda v: v.fitness)
        
    if load_diffs and champion:
         diff_text = load_git_diff_text(repo_root, state.base_branch, champion.branch_name, state.target_rel_path)
         variants[champion.variant_id] = replace(champion, diff_snippet=diff_text, diff_summary=annotate_diff_plain_english(diff_text, champion.strategy))

    return EvolutionReport(
        run_id=state.run_id,
        target_rel_path=state.target_rel_path,
        baseline_ms=float(baseline.median_ms),
        baseline_throughput_mb_s=getattr(baseline, "throughput_mb_s", 0.0),
        baseline_complexity=int(baseline.total_complexity),
        champion_id=state.champion_id,
        champion_branch=champion.branch_name if champion else None,
        champion_speedup=champion.speedup if champion else 0.0,
        champion_ms=champion.median_ms if champion else 0.0,
        champion_complexity=champion.complexity if champion else 0,
        total_generations=state.generation,
        resumed_count=state.resumed_count,
        chain_valid=chain_valid,
        chain_events=chain_events,
        variants=list(variants.values()),
        generations=list(generations.values()),
        survivors=survivors,
        fossils=fossils,
        cheaters=cheaters,
    )
