from .roles import Role

class Policy:
    def __init__(self):
        self.roles = {}
        self.users = {}

    def add_role(self, name, parents=(), allow=(), deny=()):
        self.roles[name] = Role(name, tuple(parents), tuple(allow), tuple(deny))

    def assign(self, user, role):
        self.users.setdefault(user, set()).add(role)

    def _role_check(self, name, action, resource):
        role = self.roles.get(name)
        if role is None:
            return False
        requested = action + ":" + resource
        if requested in role.allow or "*:*" in role.allow:
            return True
        return any(self._role_check(parent, action, resource) for parent in role.parents)

    def check(self, user, action, resource):
        return any(self._role_check(role, action, resource) for role in self.users.get(user, ()))
