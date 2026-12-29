from .roles import Role, matches


class Policy:
    def __init__(self):
        self.roles = {}
        self.users = {}
        self.suspended = set()

    def add_role(self, name, parents=(), allow=(), deny=()):
        if name in self.roles:
            raise ValueError(f"duplicate role: {name}")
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

    def _ancestors(self, name, seen):
        if name in seen or name not in self.roles:
            return
        seen.add(name)
        for parent in self.roles[name].parents:
            self._ancestors(parent, seen)

    def _decision(self, user, action, resource):
        if user in self.suspended:
            return "deny"
        seen = set()
        for role_name in self.users.get(user, ()):
            self._ancestors(role_name, seen)
        allowed = False
        for name in seen:
            role = self.roles[name]
            if any(matches(rule, action, resource) for rule in role.deny):
                return "deny"
            if any(matches(rule, action, resource) for rule in role.allow):
                allowed = True
        return "allow" if allowed else "default_deny"

    def explain(self, user, action, resource):
        return self._decision(user, action, resource)

    def check(self, user, action, resource):
        return self._decision(user, action, resource) == "allow"
