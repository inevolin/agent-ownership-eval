from .errors import QueryError
from .scope import Scope
from .functions import Function
from .operators import binary, number

def statement(node, scope):
    if node[0] == "def":
        child = Scope(scope)
        f = Function(node[2], node[3], child)
        child.define(node[1], f)
        return scope.define(node[1], f)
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
    if kind == "match":
        value = evaluate(node[1], scope)
        for pattern, body in node[2]:
            child = Scope(scope)
            if pattern[0] == "literal":
                if value != pattern[1]:
                    continue
            elif pattern[0] == "bind":
                child.define(pattern[1], value)
            return evaluate(body, child)
        raise QueryError("No matching branch")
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
            return evaluate(node[3], scope) if a else a
        if op == "or":
            return a if a else evaluate(node[3], scope)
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
        child = Scope(f.scope)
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
