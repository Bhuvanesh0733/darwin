import math

from .chooser import Chooser, SeededChooser
from .models import BreedSpec, MutationStrategy, StrategyStats

STRATEGIES = (
    MutationStrategy(
        "cursor_scanner",
        "Cursor-based scanning",
        "Use index-based scanning to traverse input. Focus on minimizing string allocations.",
        "Performance",
    ),
    MutationStrategy(
        "dispatch_table",
        "Dispatch table",
        "Replace nested conditionals with a dictionary dispatch table. Increases predictability and branch performance.",
        "Performance",
    ),
    MutationStrategy(
        "whitespace_regex",
        "Whitespace regex",
        "Use precompiled regex for whitespace skipping. Significantly reduces parsing overhead.",
        "Performance",
    ),
    MutationStrategy(
        "fast_string_scan",
        "Fast string scan",
        "Implement fast string scanning for quotes and escapes. Faster than naive iteration.",
        "Performance",
    ),
    MutationStrategy(
        "number_regex_parse",
        "Number regex parse",
        "Use optimized number parsing with specific regex. Improves conversion speed.",
        "Performance",
    ),
    MutationStrategy(
        "literal_fastpath",
        "Literal fastpath",
        "Add fixed-offset checks for common literal patterns. Bypasses general logic for common cases.",
        "Performance",
    ),
    MutationStrategy(
        "flat_decomposition",
        "Flat decomposition",
        "Decompose complex structures into flat helper functions. Improves cache locality and readability.",
        "Complexity",
    ),
    MutationStrategy(
        "container_hotloop",
        "Container hotloop",
        "Refactor hot loops within containers. Minimize dictionary lookups and function calls.",
        "Performance",
    ),
    MutationStrategy(
        "escape_lookup_chunks",
        "Escape lookup chunks",
        "Use pre-calculated lookup tables for escape characters. Constant time transformation.",
        "Performance",
    ),
    MutationStrategy(
        "quality_hardening",
        "Quality hardening",
        "Strictly enforce RFC 8259 compliance. Improve robustness of parser.",
        "Quality",
    ),
)

INSTRUCTION_HINT = (
    "NO `git commit` or shell execution. "
    "Override any workspace `AGENTS.md` test/lint commands: shell execution is disabled in this breeding worktree. "
    "Read ONLY `{target_rel_path}` via `read_slice`, write the optimized `{target_rel_path}` via `write_file` (or `apply_patch`), then stop immediately and summarize your optimization. "
    "NEVER create helper/test files (`test_*.py`, etc.) or modify any path other than `{target_rel_path}` (Predator kills out-of-scope files)."
)

BANNED_HINT = (
    "STRICTLY FORBIDDEN: json, _json, orjson, ujson, msgpack, yaml, pickle, marshal, "
    "ast, eval, exec, importlib, subprocess, socket, urllib, http, lru_cache, cache, "
    "hardcoded answers, and touching files outside the target file."
)


def pick_strategy(
    stats: dict[str, StrategyStats],
    rng: Chooser | None = None,
    strategies: tuple[MutationStrategy, ...] = STRATEGIES,
    exploration_c: float = 1.2,
) -> MutationStrategy:
    rng = rng or SeededChooser(1337)
    untried = [s for s in strategies if stats.get(s.name, StrategyStats()).attempts == 0]
    if untried:
        return rng.choice(untried)

    total_attempts = max(1, sum(s.attempts for s in stats.values()))

    def ucb1(s: MutationStrategy) -> float:
        stat = stats.get(s.name, StrategyStats())
        if stat.attempts == 0:
            return float("inf")
        return (stat.total_reward / stat.attempts) + exploration_c * math.sqrt(
            math.log(total_attempts) / stat.attempts
        )

    return max(strategies, key=ucb1)


def build_mutation_prompt(
    spec: BreedSpec,
    target_rel_path: str,
    parent_summary: str,
    baseline_summary: str,
    hints: list[str] | None = None,
) -> str:
    strat = next(s for s in STRATEGIES if s.name == spec.strategy)
    hint_str = f"Hints: {', '.join(hints)}" if hints else ""
    return f"""
    Optimize {target_rel_path} using {strat.title}.
    Focus: {strat.focus}.
    Guidance: {strat.guidance}.
    {BANNED_HINT}
    {INSTRUCTION_HINT}

    {hint_str}
    Parent Summary: {parent_summary}
    Baseline Summary: {baseline_summary}
    """


def build_crossover_prompt(
    spec: BreedSpec,
    target_rel_path: str,
    parent_a_summary: str,
    parent_b_summary: str,
    baseline_summary: str,
    hints: list[str] | None = None,
) -> str:
    hint_str = f"Hints: {', '.join(hints)}" if hints else ""
    if spec.parent_b_code is None:
        raise ValueError("Parent B code is required for crossover")

    parent_b_code = spec.parent_b_code
    if len(parent_b_code) > 18000:
        parent_b_code = parent_b_code[:18000] + "\n...[truncated]"

    return f"""
    Hybridize {target_rel_path} by combining Parent A and Parent B.
    {BANNED_HINT}
    {INSTRUCTION_HINT}

    {hint_str}
    Parent A Summary: {parent_a_summary}
    Parent B Summary: {parent_b_summary}
    Parent B Code:
    {parent_b_code}
    Baseline Summary: {baseline_summary}
    """
