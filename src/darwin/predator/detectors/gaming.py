import ast


class GamingVisitor(ast.NodeVisitor):
    def __init__(self):
        self.flags = []

    def visit_Assign(self, node):
        for target in node.targets:
            if (
                isinstance(target, ast.Attribute)
                and isinstance(target.value, ast.Name)
                and target.value.id == "time"
            ):
                self._add_flag(node, f"Monkeypatching time.{target.attr}")
        self.generic_visit(node)

    def visit_Call(self, node):
        if (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "os"
            and node.func.attr in ["getenv", "environ"]
        ):
            self._add_flag(node, f"Environment sniffing: os.{node.func.attr}")
        self.generic_visit(node)

    def _add_flag(self, node, evidence):
        from darwin.predator.models import CheatFlag

        self.flags.append(
            CheatFlag(
                detector="gaming",
                message=f"Benchmark gaming detected: {evidence}",
                evidence=evidence,
                line=node.lineno,
            )
        )
