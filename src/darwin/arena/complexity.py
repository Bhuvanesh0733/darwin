from pathlib import Path

# Assuming complexipy is available in the environment
import complexipy

from darwin.arena.models import ComplexityResult
from darwin.arena.sandbox import resolve_safe_path


def measure_complexity(file_path: Path, allowed_root: Path) -> ComplexityResult:
    safe_path = resolve_safe_path(file_path, allowed_root)
    
    with open(safe_path, "r", encoding="utf-8") as f:
        loc = len(f.readlines())
        
    res = complexipy.file_complexity(str(safe_path))
    functions = {f.name: f.complexity for f in res.functions}
    
    return ComplexityResult(
        total_complexity=res.complexity,
        max_function_complexity=max(functions.values(), default=0),
        loc=loc,
        functions=functions
    )
