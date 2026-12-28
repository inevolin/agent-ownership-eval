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

    def _reachable(self, names):
        seen = set()
        stack = list(names)
        while stack:
            name = stack.pop()
            if name in seen:
                continue
            role = self.roles.get(name)
            if role is None:
                continue
            seen.add(name)
            stack.extend(role.parents)
        return [self.roles[name] for name in seen]

    def check(self, user, action, resource):
        roles = self._reachable(self.users.get(user, ()))
        allowed = False
        for role in roles:
            if any(matches(rule, action, resource) for rule in role.deny):
                return False
            if not allowed and any(matches(rule, action, resource) for rule in role.allow):
                allowed = True
        return allowed
