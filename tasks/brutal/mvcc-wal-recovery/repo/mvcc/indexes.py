def lookup(data, email):
    for key, value in data.items():
        if value[1] == email:
            return key
    return None

def check_unique(data):
    from .errors import UniqueError
    seen = set()
    for value in data.values():
        email = value[1]
        if email is not None:
            if email in seen:
                raise UniqueError("Duplicate email: " + email)
            seen.add(email)
