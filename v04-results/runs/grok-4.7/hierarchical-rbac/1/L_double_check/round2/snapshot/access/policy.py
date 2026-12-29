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

    def _decision(self, user, action, resource):
        allowed = False
        denied = False
        if user not in self.suspended:
            for role in self._walk(self.users.get(user, ())):
                if any(matches(rule, action, resource) for rule in role.allow):
                    allowed = True
                if any(matches(rule, action, resource) for rule in role.deny):
                    denied = True
        return allowed, denied

    def check(self, user, action, resource):
        if user in self.suspended:
            return False
        allowed, denied = self._decision(user, action, resource)
        return allowed and not denied

    def explain(self, user, action, resource):
        allowed, denied = self._decision(user, action, resource)
        if denied or user in self.suspended:
            return "deny"
        if allowed:
            return "allow"
        return "default_deny"
