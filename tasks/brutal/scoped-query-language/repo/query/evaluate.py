from .errors import QueryError
from .scope import Scope
from .functions import Function
from .operators import binary, number

def statement(node, scope):
    if node[0] == "let":
        return scope.define(node[1], evaluate(node[2], scope))
    if node[0] == "set":
        cell = scope.find(node[1])
        cell.value = evaluate(node[2], scope)
        return cell.value
    return evaluate(node[1], scope)

def evaluate(node, scope):
    kind = node[0]
    if kind == "literal":
        return node[1]
    if kind == "name":
        return scope.find(node[1]).value
    if kind == "list":
        return [evaluate(x, scope) for x in node[1]]
    if kind == "lambda":
        return Function(node[1], node[2], scope)
    if kind == "if":
        return evaluate(node[2] if evaluate(node[1], scope) else node[3], scope)
    if kind == "block":
        child = Scope(scope)
        result = None
        for item in node[1]:
            result = statement(item, child)
        return result
    if kind == "binary":
        op = node[1]
        a = evaluate(node[2], scope)
        if op == "and":
            b = evaluate(node[3], scope)
            return b if a else a
        if op == "or":
            b = evaluate(node[3], scope)
            return a if a else b
        return binary(op, a, evaluate(node[3], scope))
    if kind == "unary":
        a = evaluate(node[2], scope)
        if node[1] == "not":
            return not a
        if not number(a):
            raise QueryError("Invalid negation")
        return -a
    if kind == "call":
        f = evaluate(node[1], scope)
        args = [evaluate(x, scope) for x in node[2]]
        if not isinstance(f, Function) or len(args) != len(f.params):
            raise QueryError("Invalid call")
        child = Scope(scope)
        for name, value in zip(f.params, args):
            child.define(name, value)
        return evaluate(f.body, child)
    if kind == "index":
        a = evaluate(node[1], scope)
        b = evaluate(node[2], scope)
        if not isinstance(a, (list, str)) or not isinstance(b, int) or isinstance(b, bool):
            raise QueryError("Invalid index")
        try:
            return a[b]
        except IndexError as exc:
            raise QueryError("Index out of range") from exc
    raise QueryError("Unknown expression")
