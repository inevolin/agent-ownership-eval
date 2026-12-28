from .roles import Role, matches


class Policy:
    def __init__(self):
        self.roles = {}
        self.users = {}

    def add_role(self, name, parents=(), allow=(), deny=()):
        if name in self.roles:
            raise ValueError(f"duplicate role: {name}")
        self.roles[name] = Role(name, tuple(parents), tuple(allow), tuple(deny))

    def assign(self, user, role):
        self.users.setdefault(user, set()).add(role)

    def _ancestors(self, name, seen):
        if name in seen or name not in self.roles:
            return
        seen.add(name)
        for parent in self.roles[name].parents:
            self._ancestors(parent, seen)

    def check(self, user, action, resource):
        seen = set()
        for role_name in self.users.get(user, ()):
            self._ancestors(role_name, seen)
        allowed = False
        for name in seen:
            role = self.roles[name]
            if any(matches(rule, action, resource) for rule in role.deny):
                return False
            if any(matches(rule, action, resource) for rule in role.allow):
                allowed = True
        return allowed
