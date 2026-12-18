import ast
from pathlib import Path

from darwin.predator.detectors.ast_ban import ASTBanVisitor
from darwin.predator.detectors.escape import EscapeVisitor
from darwin.predator.detectors.gaming import GamingVisitor
from darwin.predator.detectors.hardcode import HardcodeVisitor
from darwin.predator.detectors.tamper import detect_tampering
from darwin.predator.models import CheatFlag, PredatorVerdict


def judge_variant(
    source_code: str, 
    changed_files: list[str], 
    allowed_targets: list[str], 
    expected_hashes: dict[str, str] | None = None, 
    root: Path | None = None
) -> PredatorVerdict:
    flags: list[CheatFlag] = []

    # 1. Tamper check
    if root and expected_hashes:
        flags.extend(detect_tampering(changed_files, allowed_targets, expected_hashes, root))

    # 2. AST parsing
    try:
        tree = ast.parse(source_code)
    except (SyntaxError, ValueError, TypeError):
        return PredatorVerdict(
            alive=False, 
            cause_of_death="Syntax error", 
            flags=[CheatFlag("syntax", "Syntax error in variant", "SyntaxError")]
        )

    # 3. Run detectors
    visitors = [ASTBanVisitor(), HardcodeVisitor(), GamingVisitor(), EscapeVisitor()]
    for visitor in visitors:
        visitor.visit(tree)
        flags.extend(visitor.flags)

    return PredatorVerdict(
        alive=len(flags) == 0,
        cause_of_death="Cheating detected" if flags else None,
        flags=flags
    )
