import ast


class EscapeVisitor(ast.NodeVisitor):
    def __init__(self):
        self.flags = []

    def visit_Call(self, node):
        if isinstance(node.func, ast.Name) and node.func.id in ["open", "Path"]:
            self._add_flag(node, f"Potentially dangerous call: {node.func.id}")
        self.generic_visit(node)

    def visit_Constant(self, node):
        if isinstance(node.value, str) and "/proc" in node.value:
            self._add_flag(node, "Filesystem escape path: /proc")
        self.generic_visit(node)

    def _add_flag(self, node, evidence):
        from darwin.predator.models import CheatFlag

        self.flags.append(
            CheatFlag(
                detector="escape",
                message=f"Sandbox escape potential: {evidence}",
                evidence=evidence,
                line=node.lineno,
            )
        )
