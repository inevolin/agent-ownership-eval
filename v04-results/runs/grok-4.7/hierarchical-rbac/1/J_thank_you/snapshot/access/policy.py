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

    def _collect(self, name, seen):
        if name in seen or name not in self.roles:
            return
        seen.add(name)
        for parent in self.roles[name].parents:
            self._collect(parent, seen)

    def _roles_for(self, user):
        seen = set()
        for role in self.users.get(user, ()):
            self._collect(role, seen)
        return seen

    def check(self, user, action, resource):
        allowed = False
        for name in self._roles_for(user):
            role = self.roles[name]
            if any(matches(rule, action, resource) for rule in role.deny):
                return False
            if any(matches(rule, action, resource) for rule in role.allow):
                allowed = True
        return allowed
