# Implement incremental spreadsheet evaluation

Complete the sheet package, an incremental spreadsheet with lazy formulas. The existing code handles only constant cells and simple references.

- Workbook() creates an empty workbook. Workbook.set(name, value) sets a cell. A value is an integer, None, or a Formula. Formula is created by formula(text).
- Formula syntax: integer literals, cell names (letters followed by letters, digits, or underscores), + - * / with normal precedence and left associativity, parentheses, unary minus, and functions sum(...), choose(condition, yes, no), and ref(...).
  - sum accepts zero or more arguments and treats None as 0.
  - if evaluates only the selected branch. Only dependencies of the selected branch are active.
  - ref takes one cell name as its argument and returns that cell's value.
- Workbook.get(name) returns the cell value. Unset cells have value None. Arithmetic with None raises EvalError. Division by zero raises EvalError. Division uses true division.
- Cycles raise CycleError when a cycle is reached during evaluation. A cycle through an inactive branch does not cause an error.
- Workbook.batch(updates) applies a dictionary of updates atomically. If any update has an invalid value or invalid formula syntax, raise ValueError and change nothing. Evaluation errors do not prevent setting cells.
- Workbook.delete(name) removes a cell, making it equivalent to unset.
- Workbook.evaluate_count(name) returns the number of times that cell's formula or constant was evaluated.
- Cache evaluated values, including evaluation errors. Recompute a cell only if an active dependency changed value or the cell itself was set or deleted. If a dependency is recomputed but its value is unchanged, do not recompute downstream cells that depend on it.
- Workbook.subscribe(name, callback) calls callback(name, old, new) after a completed set, delete, or batch if the subscribed cell's value changed. Errors are represented to subscribers by the string "<error>". Subscribers see the fully updated workbook. Return an unsubscribe function.
- Notifications are delivered in subscription order. If a callback changes the workbook, finish delivering the current notifications first, then deliver notifications for the nested change.
