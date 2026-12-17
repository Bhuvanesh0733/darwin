import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class TargetConfig:
    """Configuration for the target project."""
    paths: list[str]
    test_command: str
    bench_command: str
    oracle: str
    banned_imports: list[str]

@dataclass
class EvolutionConfig:
    """Configuration for evolution parameters."""
    population: int
    survivors: int
    concurrency: int
    tournament_k: int
    crossover_count: int
    plateau_generations: int
    time_budget_hours: float

@dataclass
class FitnessConfig:
    """Configuration for fitness evaluation."""
    speed_weight: float
    complexity_weight: float
    sonar_weight: float

@dataclass
class DarwinConfig:
    """Main application configuration."""
    target: TargetConfig
    evolution: EvolutionConfig
    fitness: FitnessConfig

def load_config(path: Path | None = None) -> DarwinConfig:
    """Load configuration from a TOML file."""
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
        raise ValueError(f"Missing config section: {e}") from e
    except TypeError as e:
        raise ValueError(f"Invalid config format: {e}") from e
