from .errors import EvalError

def capture(fn):
    try:
        return ("ok", fn())
    except EvalError as exc:
        return ("error", type(exc), str(exc))

def unwrap(result):
    if result[0] == "error":
        raise result[1](result[2])
    return result[1]

def public(result):
    return "<error>" if result[0] == "error" else result[1]
