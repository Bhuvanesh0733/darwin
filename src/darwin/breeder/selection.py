from darwin.arena.fitness import pareto_front
from darwin.arena.models import EvaluationResult

from .chooser import Chooser, SeededChooser


def select_tournament(
    survivors: list[EvaluationResult],
    k: int = 3,
    rng: Chooser | None = None
) -> EvaluationResult:
    if not survivors:
        raise ValueError("No survivors")
    if k <= 0:
        raise ValueError("k must be > 0")
        
    chooser = rng or SeededChooser(1337)
    candidates = chooser.sample(survivors, min(k, len(survivors)))
    return max(candidates, key=lambda r: r.fitness.total)

def select_parents(
    survivors: list[EvaluationResult],
    population_size: int,
    crossover_count: int = 2,
    tournament_k: int = 3,
    seed: int = 1337
) -> list[tuple[EvaluationResult, EvaluationResult | None]]:
    if population_size <= 0 or not survivors:
        raise ValueError("Invalid population size or survivors")
    
    rng = SeededChooser(seed)
    front = pareto_front(survivors)
    ranked = sorted(survivors, key=lambda r: r.fitness.total, reverse=True)
    
    # Use front if available, else ranked
    candidates_for_pa = front if front else ranked
    
    pairs: list[tuple[EvaluationResult, EvaluationResult | None]] = []
    
    # Crossover
    for _ in range(min(crossover_count, population_size)):
        if len(survivors) >= 2:
            pa = rng.choice(candidates_for_pa)
            
            # Pick pb distinct from pa
            others = [r for r in ranked if r.variant_id != pa.variant_id]
            if not others:
                # Fallback if no distinct parent available
                pairs.append((pa, None))
            else:
                pb = rng.choice(others)
                pairs.append((pa, pb))
        else:
            pairs.append((ranked[0], None))
            
    # Fill remaining slots
    elite_added = False
    while len(pairs) < population_size:
        # If elite not added, add it
        if not elite_added:
            pairs.append((ranked[0], None))
            elite_added = True
        else:
            parent = select_tournament(survivors, tournament_k, rng)
            pairs.append((parent, None))
        
    return pairs
