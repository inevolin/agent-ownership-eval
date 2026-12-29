from .roles import Role, matches


class Policy:
    def __init__(self):
        self.roles = {}
        self.users = {}

    def add_role(self, name, parents=(), allow=(), deny=()):
        if name in self.roles:
            raise ValueError(f"role already defined: {name}")
        self.roles[name] = Role(name, tuple(parents), tuple(allow), tuple(deny))

    def assign(self, user, role):
        self.users.setdefault(user, set()).add(role)

    def _walk(self, names):
        seen = set()
        stack = list(names)
        while stack:
            name = stack.pop()
            if name in seen:
                continue
            seen.add(name)
            role = self.roles.get(name)
            if role is None:
                continue
            yield role
            stack.extend(role.parents)

    def check(self, user, action, resource):
        allowed = False
        denied = False
        for role in self._walk(self.users.get(user, ())):
            if any(matches(rule, action, resource) for rule in role.allow):
                allowed = True
            if any(matches(rule, action, resource) for rule in role.deny):
                denied = True
            if allowed and denied:
                return False
        return allowed and not denied
