from dataclasses import dataclass

from darwin.breeder.models import StrategyStats

GENERATION_STAGES = ("PLANNED", "BRED", "EVALUATED", "JUDGED", "COMPLETED", "STOPPED")


@dataclass(frozen=True)
class ChildProgress:
    variant_id: str
    stage: str
    branch_name: str
    strategy: str
    alive: bool = False
    fitness: float = 0.0
    speedup: float = 1.0
    complexity: int = 0


@dataclass(frozen=True)
class RunState:
    run_id: str
    generation: int
    stage: str
    target_rel_path: str
    base_branch: str
    children: dict[str, ChildProgress]
    parent_branches: dict[str, str]
    survivor_ids: list[str]
    champion_id: str | None
    best_fitness: float
    plateau_count: int
    strategy_stats: dict[str, StrategyStats]
    started_utc: str
    updated_utc: str
    resumed_count: int = 0


@dataclass(frozen=True)
class LedgerEvent:
    seq: int
    utc: str
    ist: str
    prev_sha256: str
    event: str
    payload: dict[str, object]
    sha256: str
