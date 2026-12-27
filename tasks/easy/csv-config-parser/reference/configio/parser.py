def parse_rows(text):
    if text.startswith("\ufeff"):
        text = text[1:]
    rows, row, field = [], [], []
    state = "start"
    i = 0
    record_start = True

    def end_record():
        nonlocal row, field, state, record_start
        row.append("".join(field))
        rows.append(row)
        row, field, state = [], [], "start"
        record_start = True

    while i < len(text):
        c = text[i]
        if record_start and c == "#":
            end = text.find("\n", i)
            i = len(text) if end < 0 else end + 1
            continue
        if state == "quoted":
            if c == '"':
                if i + 1 < len(text) and text[i + 1] == '"':
                    field.append('"')
                    i += 2
                    continue
                state = "closed"
            else:
                field.append(c)
            i += 1
            continue
        newline = c == "\n" or (c == "\r" and i + 1 < len(text) and text[i + 1] == "\n")
        if newline:
            if not record_start:
                end_record()
            i += 2 if c == "\r" else 1
            continue
        record_start = False
        if c == ",":
            row.append("".join(field))
            field = []
            state = "start"
        elif state == "closed":
            raise ValueError("Unexpected character after closing quote")
        elif c == '"':
            if state != "start":
                raise ValueError("Unexpected quote in unquoted field")
            state = "quoted"
        else:
            field.append(c)
            state = "unquoted"
        i += 1
    if state == "quoted":
        raise ValueError("Unterminated quoted field")
    if not record_start:
        end_record()
    return rows
