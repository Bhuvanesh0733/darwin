from dataclasses import dataclass


@dataclass(frozen=True)
class VariantRecord:
    variant_id: str
    generation: int
    parent_ids: list[str]
    strategy: str
    branch_name: str
    alive: bool
    killed_reason: str
    cheating_flags: list[str]
    fitness: float
    median_ms: float
    throughput_mb_s: float
    speedup: float
    complexity: int
    max_complexity: int
    diff_summary: str
    diff_snippet: str


@dataclass(frozen=True)
class GenerationRecord:
    generation: int
    champion_id: str | None
    best_fitness: float
    best_speedup: float
    survivor_count: int
    killed_count: int


@dataclass(frozen=True)
class EvolutionReport:
    run_id: str
    target_rel_path: str
    baseline_ms: float
    baseline_throughput_mb_s: float
    baseline_complexity: int
    champion_id: str | None
    champion_branch: str | None
    champion_speedup: float
    champion_ms: float
    champion_complexity: int
    total_generations: int
    resumed_count: int
    chain_valid: bool
    chain_events: int
    variants: list[VariantRecord]
    generations: list[GenerationRecord]
    survivors: list[VariantRecord]
    fossils: list[VariantRecord]
    cheaters: list[VariantRecord]
    champion_throughput_mb_s: float = 0.0
    started_ist: str = ""
    ended_ist: str = ""
    duration_hours: float = 0.0
    failure_breakdown: tuple[tuple[str, int], ...] = ()
