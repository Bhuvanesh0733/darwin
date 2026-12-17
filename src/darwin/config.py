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

def load_config(path: Path | None = None, allowed_root: Path | None = None) -> DarwinConfig:
    """Load configuration from a TOML file."""
    root = (allowed_root or Path.cwd()).resolve()
    if path is None:
        candidate = root / "darwin.toml"
    else:
        candidate = (path if path.is_absolute() else root / path)
    
    target = candidate.resolve()
    if not target.is_relative_to(root) or target.suffix != ".toml":
        raise ValueError(f"Unsafe config path: {path}")

    if not target.is_file():
        raise FileNotFoundError(f"Config file not found: {target}")
    
    with target.open("rb") as f:
        data = tomllib.load(f)
        
    try:
        return DarwinConfig(
            target=TargetConfig(**data["target"]),
            evolution=EvolutionConfig(**data["evolution"]),
            fitness=FitnessConfig(**data["fitness"]),
        )
    except (KeyError, TypeError) as e:
        raise ValueError(f"Invalid config format: {e}") from e
