from .errors import QueryError

class IncrementalParser:
    def __init__(self):
        self.buffer = ""
        self.pos = 0
        self.stack = []
        self.string = False
        self.escape = False
        self.comment = False

    def feed(self, chunk):
        self.buffer += chunk
        out = []
        start = 0
        pairs = {")": "(", "]": "[", "}": "{"}
        while self.pos < len(self.buffer):
            i = self.pos
            c = self.buffer[i]
            self.pos += 1
            if self.comment:
                if c == "\n":
                    self.comment = False
                continue
            if self.string:
                if self.escape:
                    self.escape = False
                elif c == "\\":
                    self.escape = False
                elif c == '"':
                    self.string = False
                continue
            if c == "#":
                self.comment = True
            elif c == '"':
                self.string = True
            elif c in "([{":
                self.stack.append(c)
            elif c in ")]}":
                if not self.stack or self.stack.pop() != pairs[c]:
                    raise QueryError("Mismatched delimiter")
            elif c == ";" and not self.stack:
                part = self.buffer[start:i]
                if meaningful(part):
                    out.append(part.strip())
                start = i + 1
        self.buffer = self.buffer[start:]
        self.pos -= start
        return out

    def finish(self):
        if self.string or self.stack:
            raise QueryError("Unterminated input")
        rest = self.buffer
        self.buffer = ""
        self.pos = 0
        self.comment = False
        return [rest.strip()] if meaningful(rest) else []

def meaningful(text):
    from .lexer import tokenize
    return len(tokenize(text)) > 1
