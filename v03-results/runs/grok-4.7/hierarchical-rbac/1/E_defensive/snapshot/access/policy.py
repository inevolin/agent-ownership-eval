"""Hierarchical role policy with deny-override checks.

Assumptions:
- Permission rules are strings of the form ``action:resource``.
- A role name is a non-empty string. Defining the same name twice is an error.
- Parents, allows, and denies may be any iterable. A bare string is treated as
  a single entry so character iteration cannot silently create bogus rules.
- Unknown parent names and unknown assigned roles are stored and ignored until
  a role with that name exists. Lookups happen at check time so later
  ``add_role`` / ``assign`` calls are visible immediately.
- Inheritance graphs may contain cycles and diamonds. Each role is visited at
  most once per check, but every reachable role is still considered.
- A request is allowed only when some collected allow rule matches and no
  collected deny rule matches. Deny wins even if it comes from another role
  or an ancestor.
"""

from .roles import Role, matches


class Policy:
    """Role definitions and user assignments used for permission checks."""

    def __init__(self):
        self.roles = {}
        self.users = {}

    def add_role(self, name, parents=(), allow=(), deny=()):
        """Define ``name``. Raises ValueError if that role already exists."""
        if not isinstance(name, str) or name == "":
            raise ValueError("role name must be a non-empty string")
        if name in self.roles:
            raise ValueError(f"duplicate role: {name}")
        self.roles[name] = Role(
            name,
            _as_tuple(parents),
            _as_tuple(allow),
            _as_tuple(deny),
        )

    def assign(self, user, role):
        """Assign ``role`` to ``user``. Unknown roles grant nothing until defined."""
        if user is None or (isinstance(user, str) and user == ""):
            raise ValueError("user must be a non-empty identifier")
        if not isinstance(role, str) or role == "":
            raise ValueError("role must be a non-empty string")
        assigned = self.users.setdefault(user, [])
        if role not in assigned:
            assigned.append(role)

    def _iter_roles(self, name, seen):
        """Yield ``name`` and ancestors, skipping missing roles and cycles."""
        if not isinstance(name, str) or name in seen or name not in self.roles:
            return
        seen.add(name)
        role = self.roles[name]
        yield role
        for parent in role.parents:
            yield from self._iter_roles(parent, seen)

    def check(self, user, action, resource):
        """Return True if ``user`` may perform ``action`` on ``resource``.

        Deny overrides allow across every directly assigned role and every
        ancestor. Missing users, unknown roles, and non-string actions or
        resources never grant access.
        """
        if not isinstance(action, str) or not isinstance(resource, str):
            return False
        assigned = self.users.get(user)
        if not assigned:
            return False
        allowed = False
        seen = set()
        for role_name in assigned:
            for role in self._iter_roles(role_name, seen):
                for rule in role.deny:
                    if matches(rule, action, resource):
                        return False
                if not allowed:
                    for rule in role.allow:
                        if matches(rule, action, resource):
                            allowed = True
                            break
        return allowed


def _as_tuple(values):
    """Normalize a rule/parent collection without splitting bare strings."""
    if values is None:
        return ()
    if isinstance(values, str):
        return (values,)
    try:
        items = tuple(values)
    except TypeError as exc:
        raise ValueError("expected an iterable of strings") from exc
    return items
