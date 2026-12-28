from .roles import Role, matches


class Policy:
    def __init__(self):
        self.roles = {}
        self.users = {}
        self.suspended = set()

    def add_role(self, name, parents=(), allow=(), deny=()):
        if name in self.roles:
            raise ValueError(f"role already defined: {name}")
        self.roles[name] = Role(name, tuple(parents), tuple(allow), tuple(deny))

    def remove_role(self, name):
        self.roles.pop(name, None)

    def assign(self, user, role):
        self.users.setdefault(user, set()).add(role)

    def revoke(self, user, role):
        roles = self.users.get(user)
        if roles is not None:
            roles.discard(role)

    def suspend(self, user):
        self.suspended.add(user)

    def restore(self, user):
        self.suspended.discard(user)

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
        return self.explain(user, action, resource) == "allow"

    def explain(self, user, action, resource):
        if user in self.suspended:
            return "deny"
        roles = self._reachable(self.users.get(user, ()))
        allowed = False
        for role in roles:
            if any(matches(rule, action, resource) for rule in role.deny):
                return "deny"
            if not allowed and any(matches(rule, action, resource) for rule in role.allow):
                allowed = True
        return "allow" if allowed else "default_deny"
