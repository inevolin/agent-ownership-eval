from .roles import Role, matches

class Policy:
    def __init__(self):
        self.roles = {}
        self.users = {}

    def add_role(self, name, parents=(), allow=(), deny=()):
        if name in self.roles:
            raise ValueError("Role already exists")
        self.roles[name] = Role(name, tuple(parents), tuple(allow), tuple(deny))

    def assign(self, user, role):
        self.users.setdefault(user, set()).add(role)

    def effective_roles(self, user):
        seen = set()
        pending = list(self.users.get(user, ()))
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            seen.add(name)
            role = self.roles.get(name)
            if role is not None:
                yield role
                pending.extend(role.parents)

    def check(self, user, action, resource):
        allowed = False
        for role in self.effective_roles(user):
            if any(matches(rule, action, resource) for rule in role.deny):
                return False
            if any(matches(rule, action, resource) for rule in role.allow):
                allowed = True
        return allowed
