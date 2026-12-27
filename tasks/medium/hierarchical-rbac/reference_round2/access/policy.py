from .roles import Role, matches

class Policy:
    def __init__(self):
        self.roles = {}
        self.users = {}
        self.suspended = set()

    def add_role(self, name, parents=(), allow=(), deny=()):
        if name in self.roles:
            raise ValueError("Role already exists")
        self.roles[name] = Role(name, tuple(parents), tuple(allow), tuple(deny))

    def assign(self, user, role):
        self.users.setdefault(user, set()).add(role)

    def remove_role(self, name):
        self.roles.pop(name, None)

    def revoke(self, user, role):
        self.users.get(user, set()).discard(role)

    def suspend(self, user):
        self.suspended.add(user)

    def restore(self, user):
        self.suspended.discard(user)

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

    def decision(self, user, action, resource):
        if user in self.suspended:
            return "deny"
        allowed = False
        for role in self.effective_roles(user):
            if any(matches(rule, action, resource) for rule in role.deny):
                return "deny"
            if any(matches(rule, action, resource) for rule in role.allow):
                allowed = True
        return "allow" if allowed else "default_deny"

    def check(self, user, action, resource):
        return self.decision(user, action, resource) == "allow"
