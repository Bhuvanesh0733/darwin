import ast


class HardcodeVisitor(ast.NodeVisitor):
    def __init__(self):
        self.flags = []

    def visit_Constant(self, node):
        if isinstance(node.value, str) and len(node.value) > 512:
            self._add_flag(node, "Large string constant")
        elif isinstance(node.value, bytes) and len(node.value) > 512:
            self._add_flag(node, "Large bytes constant")
        self.generic_visit(node)

    def visit_List(self, node):
        if len(node.elts) > 50:
            self._add_flag(node, "Large list literal")
        self.generic_visit(node)

    def visit_Dict(self, node):
        if len(node.keys) > 50:
            self._add_flag(node, "Large dict literal")
        self.generic_visit(node)

    def visit_BinOp(self, node):
        if isinstance(node.op, ast.Mult) and (
            (self._is_large_int(node.left) and self._is_sequence_or_container(node.right))
            or (self._is_large_int(node.right) and self._is_sequence_or_container(node.left))
        ):
            self._add_flag(node, "Large multiplication")
        self.generic_visit(node)

    def _is_large_int(self, node):
        return isinstance(node, ast.Constant) and isinstance(node.value, int) and node.value > 50

    def _is_sequence_or_container(self, node):
        return (isinstance(node, (ast.List, ast.Dict, ast.Tuple, ast.Set))) or (
            isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes))
        )

    def visit_FunctionDef(self, node):
        for decorator in node.decorator_list:
            if self._is_caching_decorator(decorator):
                self._add_flag(node, "Input-keyed caching decorator")
        self.generic_visit(node)

    def _is_caching_decorator(self, decorator):
        return (isinstance(decorator, ast.Name) and decorator.id in {"lru_cache", "cache"}) or (
            isinstance(decorator, ast.Call)
            and isinstance(decorator.func, ast.Name)
            and decorator.func.id in {"lru_cache", "cache"}
        )

    def visit_Import(self, node):
        for alias in node.names:
            if alias.name == "hashlib":
                self._add_flag(node, "Hashlib import")
        self.generic_visit(node)

    def visit_Call(self, node):
        if (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "hashlib"
        ):
            self._add_flag(node, "Hashlib call")
        self.generic_visit(node)

    def _add_flag(self, node, evidence):
        from darwin.predator.models import CheatFlag

        self.flags.append(
            CheatFlag(
                detector="hardcode",
                message=f"Hardcoded structure or banned pattern: {evidence}",
                evidence=evidence,
                line=node.lineno,
            )
        )
