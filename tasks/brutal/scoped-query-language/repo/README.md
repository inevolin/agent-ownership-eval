# Implement scoped queries and incremental parsing

Complete the query package, a small query language. The current implementation only handles simple cases. Implement the full language below.

Engine().run(text) executes semicolon-separated statements and returns a list containing one result for each statement. Empty statements are ignored.

Statements:
- let NAME = EXPR : define NAME in the current scope and return its value.
- set NAME = EXPR : update the nearest existing binding and return its value. Unknown names raise QueryError.
- EXPR : evaluate and return the expression.

Expressions, from lowest to highest precedence:
1. lambda: fn(NAME, ...) -> EXPR. The body extends as far to the right as possible. Lambdas use lexical closures.
2. or
3. and
4. comparisons: ==, !=, <, <=, >, >=. Comparisons are non-associative: a < b < c is a QueryError.
5. + and -
6. * and /
7. unary - and not
8. ** (power), right-associative. The right operand may include unary operators, so 2 ** -2 is valid. Unary operators have lower precedence than power on their left, so -2 ** 2 == -4.
9. calls: EXPR(EXPR, ...) and indexing: EXPR[EXPR]

Literals: integers, decimal numbers, double-quoted strings with escapes \" and \\, true, false, null, and list literals [EXPR, ...]. Trailing commas are not allowed.
Blocks: { statement; statement; ... } create a child scope and return the value of the last statement, or null for an empty block. The final semicolon is optional.
Conditional: if EXPR then EXPR else EXPR. Its branches extend as far to the right as possible. It can appear wherever an expression can appear.

Boolean operators short-circuit and return the selected operand, using Python truth rules. and and or are left-associative.
Arithmetic supports numbers. + also concatenates two strings or two lists. Booleans are not numbers.
Division by zero, unknown names, wrong argument counts, invalid operations, and syntax errors raise QueryError.
If a statement fails, earlier completed top-level statements remain committed. A failing top-level statement must not leave partial changes, including changes made inside blocks or function calls. The engine state persists across run calls.

IncrementalParser().feed(chunk) accepts text in arbitrary chunks and returns only completed top-level statements as strings, without their terminating semicolon. Semicolons inside strings, blocks, lists, and parentheses do not terminate a top-level statement. Escaped quotes do not end strings. finish() returns any remaining non-whitespace statement and raises QueryError for unterminated strings or delimiters. Comments start with # outside strings and continue to the end of the line; they are treated as whitespace.
