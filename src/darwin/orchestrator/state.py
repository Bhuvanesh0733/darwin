import json
import os
from dataclasses import asdict, replace
from pathlib import Path

from darwin.arena.sandbox import resolve_safe_path
from darwin.breeder.models import StrategyStats

from .models import GENERATION_STAGES, ChildProgress, RunState


def state_to_dict(state: RunState) -> dict[str, object]:
    return asdict(state)

def state_from_dict(data: dict[str, object]) -> RunState:
    # Handle nested dataclasses conversion if necessary
    children = {
        vid: ChildProgress(**c) if isinstance(c, dict) else c
        for vid, c in data.get("children", {}).items()
    }
    stats = {
        s: StrategyStats(**st) if isinstance(st, dict) else st
        for s, st in data.get("strategy_stats", {}).items()
    }
    return RunState(
        **{
            **data,
            "children": children,
            "strategy_stats": stats,
        }
    )

def save_state(state: RunState, state_path: Path, run_dir: Path) -> Path:
    safe_path = resolve_safe_path(state_path, run_dir)
    tmp_path = safe_path.with_suffix(".tmp")
    
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(state_to_dict(state), f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    
    os.replace(tmp_path, safe_path)
    return safe_path

def load_state(state_path: Path, run_dir: Path) -> RunState:
    safe_path = resolve_safe_path(state_path, run_dir)
    with open(safe_path, "r", encoding="utf-8") as f:
        return state_from_dict(json.load(f))

def advance_child_stage(state: RunState, child: ChildProgress, updated_utc: str | None = None) -> RunState:
    if child.stage not in GENERATION_STAGES:
        raise ValueError(f"Invalid stage: {child.stage}")
    
    new_children = {**state.children, child.variant_id: child}
    return replace(state, children=new_children, updated_utc=updated_utc or state.updated_utc)

def next_pending_children(state: RunState) -> list[str]:
    return sorted(
        [vid for vid, child in state.children.items() if child.stage != "JUDGED"]
    )
