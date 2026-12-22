import ast

BANNED_IMPORTS = {
    "json",
    "simplejson",
    "orjson",
    "ujson",
    "ctypes",
    "subprocess",
    "socket",
    "pickle",
    "importlib",
}

DANGEROUS_CALLS = {"eval", "exec", "compile", "__import__", "os.system", "os.popen"}


class ASTBanVisitor(ast.NodeVisitor):
    def __init__(self):
        self.flags = []

    def visit_Import(self, node):
        for alias in node.names:
            if alias.name in BANNED_IMPORTS:
                self._add_flag(node, alias.name)
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        if node.module in BANNED_IMPORTS:
            self._add_flag(node, node.module)
        self.generic_visit(node)

    def visit_Call(self, node):
        if isinstance(node.func, ast.Name) and node.func.id in DANGEROUS_CALLS:
            self._add_flag(node, node.func.id)
        elif isinstance(node.func, ast.Attribute) and self._is_dangerous_attribute(node.func):
            self._add_flag(node, f"{node.func.value.id}.{node.func.attr}")
        self.generic_visit(node)

    def _is_dangerous_attribute(self, node: ast.Attribute) -> bool:
        return (
            isinstance(node.value, ast.Name) and f"{node.value.id}.{node.attr}" in DANGEROUS_CALLS
        )

    def _add_flag(self, node, evidence):
        from darwin.predator.models import CheatFlag

        self.flags.append(
            CheatFlag(
                detector="ast_ban",
                message=f"Banned import or call: {evidence}",
                evidence=evidence,
                line=node.lineno,
            )
        )
