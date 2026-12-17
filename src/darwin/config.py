import tomllib
from dataclasses import dataclass
from pathlib import Path

@dataclass
class TargetConfig:
    paths: list[str]
    test_command: str
    bench_command: str
    oracle: str
    banned_imports: list[str]

@dataclass
class EvolutionConfig:
    population: int
    survivors: int
    concurrency: int
    tournament_k: int
    crossover_count: int
    plateau_generations: int
    time_budget_hours: float

@dataclass
class FitnessConfig:
    speed_weight: float
    complexity_weight: float
    sonar_weight: float

@dataclass
class DarwinConfig:
    target: TargetConfig
    evolution: EvolutionConfig
    fitness: FitnessConfig

def load_config(path: Path | None = None) -> DarwinConfig:
    if path is None:
        path = Path("darwin.toml")
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    
    with path.open("rb") as f:
        data = tomllib.load(f)
        
    try:
        return DarwinConfig(
            target=TargetConfig(**data["target"]),
            evolution=EvolutionConfig(**data["evolution"]),
            fitness=FitnessConfig(**data["fitness"]),
        )
    except KeyError as e:
        raise ValueError(f"Missing config section: {e}")
    except TypeError as e:
        raise ValueError(f"Invalid config format: {e}")
