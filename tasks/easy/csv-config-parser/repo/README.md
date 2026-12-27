# Parse quoted CSV configuration correctly

The configuration loader splits CSV text on commas and breaks on quoted values. Implement CSV parsing with these rules:

- configio.parser.parse_rows(text) returns a list of lists of strings. Support quoted commas, doubled quotes inside quoted fields, embedded newlines, LF and CRLF line endings, and an optional UTF-8 BOM at the beginning.
- Ignore completely empty lines and comment lines whose first character is #, but only when they start a new record. Preserve whitespace within fields. A quoted empty field is a real field.
- Raise ValueError for malformed CSV, including unterminated quotes, characters after a closing quote, or a quote inside an unquoted field.
- configio.loader.load_config(text) requires the header key,value. Each record must have exactly two fields. Keys are stripped of surrounding whitespace and must be nonempty and unique. Values are preserved exactly. Raise ValueError on any violation. Empty input is invalid because the header is missing.
- configio.writer.dump_config(mapping) writes a header and records in insertion order, using LF endings, and must round-trip through load_config.
