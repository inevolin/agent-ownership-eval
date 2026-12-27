import ast
from .errors import EvalError

def numeric(v):
    if v is None or not isinstance(v, (int, float)):
        raise EvalError("Expected number")
    return v

def evaluate(node, read):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return read(node.id)
    if isinstance(node, ast.UnaryOp):
        return -numeric(evaluate(node.operand, read))
    if isinstance(node, ast.BinOp):
        a = numeric(evaluate(node.left, read))
        b = numeric(evaluate(node.right, read))
        if isinstance(node.op, ast.Add):
            return a + b
        if isinstance(node.op, ast.Sub):
            return a - b
        if isinstance(node.op, ast.Mult):
            return a * b
        if b == 0:
            raise EvalError("Division by zero")
        return a / b
    if isinstance(node, ast.Call):
        name = node.func.id
        if name == "ref":
            return read(node.args[0].id)
        if name == "choose":
            yes = evaluate(node.args[1], read)
            no = evaluate(node.args[2], read)
            return yes if evaluate(node.args[0], read) else no
        if name == "sum":
            total = 0
            for arg in node.args:
                value = evaluate(arg, read)
                total += 0 if value is None else numeric(value)
            return total
    raise EvalError("Invalid expression")
