from .lexer import tokenize
from .errors import QueryError

class Parser:
    def __init__(self, text):
        self.tokens = tokenize(text)
        self.i = 0

    def peek(self):
        kind, value = self.tokens[self.i]
        if kind == "string":
            return ("literal",)
        return value

    def take(self, expected=None):
        token = self.tokens[self.i]
        if token[0] == "end" or (expected is not None and self.peek() != expected):
            raise QueryError("Unexpected token")
        self.i += 1
        return token

    def accept(self, value):
        if self.peek() == value:
            self.i += 1
            return True
        return False

    def name(self):
        kind, value = self.take()
        if kind != "name" or value in ("true", "false", "null", "fn", "def", "match", "if", "then", "else", "and", "or", "not", "let", "set"):
            raise QueryError("Expected name")
        return value

    def sequence(self, end):
        items = []
        if self.accept(end):
            return items
        while True:
            items.append(self.expr())
            if self.accept(end):
                return items
            self.take(",")

    def statement(self):
        if self.accept("def"):
            name = self.name()
            self.take("(")
            params = []
            if not self.accept(")"):
                while True:
                    params.append(self.name())
                    if self.accept(")"):
                        break
                    self.take(",")
            if len(set(params)) != len(params):
                raise QueryError("Duplicate parameter")
            self.take("=")
            return ("def", name, params, self.expr())
        for kind in ("let", "set"):
            if self.accept(kind):
                name = self.name()
                self.take("=")
                return (kind, name, self.expr())
        return ("expr", self.expr())

    def block(self, end):
        statements = []
        while True:
            if end is None and self.tokens[self.i][0] == "end":
                break
            if end is not None and self.accept(end):
                break
            if self.accept(";"):
                continue
            statements.append(self.statement())
            if self.accept(";"):
                continue
            if end is None and self.tokens[self.i][0] == "end":
                break
            if end is not None and self.peek() == end:
                continue
            raise QueryError("Expected statement separator")
        return statements

    def expr(self):
        if self.accept("match"):
            subject = self.binary(0)
            self.take("{")
            branches = []
            if not self.accept("}"):
                while True:
                    kind, value = self.tokens[self.i]
                    if kind in ("number", "string"):
                        self.i += 1
                        pattern = ("literal", value)
                    elif self.accept("true"):
                        pattern = ("literal", True)
                    elif self.accept("false"):
                        pattern = ("literal", False)
                    elif self.accept("null"):
                        pattern = ("literal", None)
                    elif self.accept("_"):
                        pattern = ("wild",)
                    else:
                        pattern = ("bind", self.name())
                    self.take("=>")
                    branches.append((pattern, self.expr()))
                    if self.accept("}"):
                        break
                    self.take(",")
            return ("match", subject, branches)
        if self.accept("fn"):
            self.take("(")
            params = []
            if not self.accept(")"):
                while True:
                    params.append(self.name())
                    if self.accept(")"):
                        break
                    self.take(",")
            if len(set(params)) != len(params):
                raise QueryError("Duplicate parameter")
            self.take("->")
            return ("lambda", params, self.expr())
        if self.accept("if"):
            cond = self.expr()
            self.take("then")
            yes = self.expr()
            self.take("else")
            no = self.expr()
            return ("if", cond, yes, no)
        return self.binary(0)

    def binary(self, level):
        levels = [("or",), ("and",), ("==", "!=", "<", "<=", ">", ">="), ("+", "-"), ("*", "/")]
        if level == len(levels):
            return self.unary()
        left = self.binary(level + 1)
        compared = False
        while self.peek() in levels[level]:
            if level == 2 and compared:
                raise QueryError("Chained comparison")
            op = self.take()[1]
            right = self.binary(level + 1)
            left = ("binary", op, left, right)
            compared = True
        return left

    def unary(self):
        if self.accept("-"):
            return ("unary", "-", self.unary())
        if self.accept("not"):
            return ("unary", "not", self.unary())
        left = self.postfix()
        if self.accept("**"):
            right = self.unary()
            return ("binary", "**", left, right)
        return left

    def postfix(self):
        node = self.primary()
        while True:
            if self.accept("("):
                node = ("call", node, self.sequence(")"))
            elif self.accept("["):
                index = self.expr()
                self.take("]")
                node = ("index", node, index)
            else:
                return node

    def primary(self):
        kind, value = self.tokens[self.i]
        if kind in ("number", "string"):
            self.i += 1
            return ("literal", value)
        for word, val in (("true", True), ("false", False), ("null", None)):
            if self.accept(word):
                return ("literal", val)
        if self.accept("("):
            node = self.expr()
            self.take(")")
            return node
        if self.accept("["):
            return ("list", self.sequence("]"))
        if self.accept("{"):
            return ("block", self.block("}"))
        if kind == "name":
            return ("name", self.name())
        raise QueryError("Expected expression")

def parse(text):
    return Parser(text).block(None)
