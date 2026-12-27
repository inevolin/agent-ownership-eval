from .errors import QueryError

def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)

def binary(op, a, b):
    try:
        if op == "==":
            return a == b
        if op == "!=":
            return a != b
        if op in ("<", "<=", ">", ">="):
            if not ((number(a) and number(b)) or (isinstance(a, str) and isinstance(b, str))):
                raise QueryError("Invalid comparison")
            return {"<": lambda: a < b, "<=": lambda: a <= b, ">": lambda: a > b, ">=": lambda: a >= b}[op]()
        if op == "+" and type(a) == type(b) and isinstance(a, (str, list)):
            return a + b
        if not (number(a) and number(b)):
            raise QueryError("Invalid arithmetic")
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            return a / b
        if op == "**":
            result = a ** b
            if isinstance(result, complex):
                raise QueryError("Complex result")
            return result
    except (ZeroDivisionError, OverflowError) as exc:
        raise QueryError(str(exc)) from exc
    raise QueryError("Unknown operator")
