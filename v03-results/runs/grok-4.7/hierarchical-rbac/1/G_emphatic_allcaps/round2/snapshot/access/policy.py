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

    def _collected(self, user):
        seen = set()
        for role_name in self.users.get(user, ()):
            self._ancestors(role_name, seen)
        return seen

    def _match_flags(self, user, action, resource):
        allowed = False
        denied = False
        for name in self._collected(user):
            role = self.roles[name]
            if any(matches(rule, action, resource) for rule in role.deny):
                denied = True
            if any(matches(rule, action, resource) for rule in role.allow):
                allowed = True
        return allowed, denied

    def check(self, user, action, resource):
        if user in self.suspended:
            return False
        allowed, denied = self._match_flags(user, action, resource)
        return allowed and not denied

    def explain(self, user, action, resource):
        allowed, denied = self._match_flags(user, action, resource)
        if user in self.suspended or denied:
            return "deny"
        if allowed:
            return "allow"
        return "default_deny"
