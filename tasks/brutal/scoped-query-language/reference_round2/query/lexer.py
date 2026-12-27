import re
from .errors import QueryError

TOKEN = re.compile(r'\s+|\#[^\n]*|(?P<number>\d+(?:\.\d+)?)|(?P<string>"(?:\\.|[^"\\])*")|(?P<name>[A-Za-z_][A-Za-z_0-9]*)|(?P<op>->|\*\*|=>|==|!=|<=|>=|[+\-*/()<>,;=\[\]{}])')

def tokenize(text):
    out = []
    pos = 0
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise QueryError("Invalid token at " + str(pos))
        pos = m.end()
        if m.lastgroup:
            kind = m.lastgroup
            value = m.group()
            if kind == "number":
                value = float(value) if "." in value else int(value)
            elif kind == "string":
                chars = []
                i = 1
                while i < len(value) - 1:
                    c = value[i]
                    if c == "\\":
                        i += 1
                        if value[i] not in ('"', "\\"):
                            raise QueryError("Invalid escape")
                        c = value[i]
                    chars.append(c)
                    i += 1
                value = "".join(chars)
            out.append((kind, value))
    out.append(("end", None))
    return out
