from pathlib import Path

import pytest

from darwin.arena.models import (
    EvaluationResult,
    FitnessBreakdown,
)
from darwin.breeder import (
    STRATEGIES,
    SeededChooser,
    build_crossover_prompt,
    build_mutation_prompt,
    pick_strategy,
    select_parents,
    select_tournament,
)
from darwin.breeder.models import BreedSpec, StrategyStats
from darwin.predator.models import PredatorVerdict


def _eval(vid: str, total: float) -> EvaluationResult:
    # Need to construct these objects; let's check their definitions
    return EvaluationResult(
        variant_id=vid,
        alive=True,
        predator=PredatorVerdict(True, None, []),
        tests=None,
        benchmark=None,
        complexity=None,
        quality=None,
        fitness=FitnessBreakdown(total, 0.8, 0.8, 1.0, 1.0, True),
    )


def test_strategies_count():
    assert len(STRATEGIES) >= 10


def test_pick_strategy():
    stats = {}
    rng = SeededChooser(42)
    strat = pick_strategy(stats, rng)
    assert strat in STRATEGIES

    stats["cursor_scanner"] = StrategyStats(attempts=10, survivors=5, total_reward=1000.0)
    # Ensure others have attempts >= 1 for test requirement, but very low reward
    for s in STRATEGIES:
        if s.name != "cursor_scanner":
            stats[s.name] = StrategyStats(attempts=1, survivors=0, total_reward=0.0)

    strat = pick_strategy(stats, rng)
    assert strat.name == "cursor_scanner"


def test_build_mutation_prompt():
    spec = BreedSpec(
        variant_id="v1",
        generation=1,
        child_index=0,
        strategy="cursor_scanner",
        parent_ids=("p1",),
        parent_branch="b",
        branch_name="test",
        worktree_path=Path("."),
    )
    prompt = build_mutation_prompt(spec, "file.py", "sum1", "sum2", hints=["avoid copies"])
    assert "Cursor-based scanning" in prompt
    assert "avoid copies" in prompt
    assert "STRICTLY FORBIDDEN" in prompt
    assert "NO `git commit`" in prompt


def test_build_crossover_prompt():
    # Test ValueError when parent_b_code is missing
    spec_missing = BreedSpec(
        variant_id="v1",
        generation=1,
        child_index=0,
        strategy="cursor_scanner",
        parent_ids=("p1", "p2"),
        parent_branch="b",
        branch_name="test",
        worktree_path=Path("."),
        is_crossover=True,
        parent_b_id="p2",
        parent_b_code=None,
    )
    with pytest.raises(ValueError):
        build_crossover_prompt(spec_missing, "file.py", "sumA", "sumB", "base")

    # Test truncation
    long_code = "a" * 20000
    spec_long = BreedSpec(
        variant_id="v1",
        generation=1,
        child_index=0,
        strategy="cursor_scanner",
        parent_ids=("p1", "p2"),
        parent_branch="b",
        branch_name="test",
        worktree_path=Path("."),
        is_crossover=True,
        parent_b_id="p2",
        parent_b_code=long_code,
    )
    prompt = build_crossover_prompt(spec_long, "file.py", "sumA", "sumB", "base")
    assert "[truncated]" in prompt


def test_select_tournament():
    s1 = _eval("v1", 10.0)
    s2 = _eval("v2", 20.0)
    winner = select_tournament([s1, s2], k=2)
    assert winner.variant_id == "v2"
    with pytest.raises(ValueError):
        select_tournament([], k=1)
    with pytest.raises(ValueError):
        select_tournament([s1], k=0)


def test_seeded_chooser():
    chooser = SeededChooser(42)
    with pytest.raises(ValueError):
        chooser.choice([])
    with pytest.raises(ValueError):
        chooser.sample([1, 2], k=-1)
    items = [1, 2, 3]
    assert len(chooser.sample(items, k=5)) == 3


def test_select_parents():
    s1 = _eval("v1", 10.0)
    s2 = _eval("v2", 20.0)
    survivors = [s1, s2]

    with pytest.raises(ValueError):
        select_parents(survivors, population_size=0)

    parents = select_parents(survivors, population_size=4, crossover_count=2)
    assert len(parents) == 4
    # Two pairs, two solo
    assert len([p for p in parents if p[1] is not None]) == 2
    assert len([p for p in parents if p[1] is None]) == 2
