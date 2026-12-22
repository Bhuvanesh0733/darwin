from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MutationStrategy:
    name: str
    title: str
    guidance: str
    focus: str


@dataclass(frozen=True)
class StrategyStats:
    attempts: int = 0
    survivors: int = 0
    total_reward: float = 0.0


@dataclass(frozen=True)
class BreedSpec:
    variant_id: str
    generation: int
    child_index: int
    strategy: str
    parent_ids: tuple[str, ...]
    parent_branch: str
    branch_name: str
    worktree_path: Path
    is_crossover: bool = False
    parent_b_id: str | None = None
    parent_b_code: str | None = None


@dataclass(frozen=True)
class BreedResult:
    spec: BreedSpec
    success: bool
    session_id: str | None
    duration_s: float
    input_tokens: int
    output_tokens: int
    cost_usd: float
    changed_files: list[str]
    error: str | None = None
