import ast
from dataclasses import dataclass

@dataclass(frozen=True)
class Formula:
    text: str

def formula(text):
    if not isinstance(text, str):
        raise ValueError("Invalid formula")
    return Formula(text)

def check(node):
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return
    if isinstance(node, ast.Name):
        return
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
        check(node.left)
        check(node.right)
        return
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        check(node.operand)
        return
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
        name = node.func.id
        if name == "sum" or (name == "choose" and len(node.args) == 3):
            for arg in node.args:
                check(arg)
            return
        if name == "ref" and len(node.args) == 1 and isinstance(node.args[0], ast.Name):
            return
    raise ValueError("Invalid formula")

def parse(text):
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise ValueError("Invalid formula") from exc
    check(tree.body)
    return tree.body
