from dataclasses import dataclass

from darwin.predator.models import PredatorVerdict


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool
    duration_ms: float


@dataclass(frozen=True)
class TestRunResult:
    passed: bool
    public_passed: bool
    fuzz_passed: bool
    holdout_passed: bool
    holdout_counts: dict[str, int]
    details: str


@dataclass(frozen=True)
class BenchmarkResult:
    median_ms: float
    min_ms: float
    max_ms: float
    throughput_mb_s: float
    raw: dict[str, float]


@dataclass(frozen=True)
class ComplexityResult:
    total_complexity: int
    max_function_complexity: int
    loc: int
    functions: dict[str, int]


@dataclass(frozen=True)
class QualityResult:
    ruff_issues: int
    bandit_issues: int
    sonar_issues: int
    quality_gate_ok: bool | None
    source: str
    raw_issues: list[dict[str, object]]


@dataclass(frozen=True)
class BaselineMetrics:
    median_ms: float
    total_complexity: int
    max_function_complexity: int
    ruff_issues: int = 1
    bandit_issues: int = 0
    throughput_mb_s: float = 0.0


@dataclass(frozen=True)
class FitnessBreakdown:
    total: float
    speed_score: float
    complexity_score: float
    sonar_score: float
    speedup: float
    gates_passed: bool


@dataclass(frozen=True)
class EvaluationResult:
    variant_id: str
    alive: bool
    predator: PredatorVerdict
    tests: TestRunResult | None
    benchmark: BenchmarkResult | None
    complexity: ComplexityResult | None
    quality: QualityResult | None
    fitness: FitnessBreakdown
