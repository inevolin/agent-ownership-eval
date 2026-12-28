"""Role records and permission-rule matching."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Role:
    """Immutable role definition.

    ``parents`` may name roles that are not defined yet. Those names grant
    nothing until ``Policy.add_role`` creates them.
    """

    name: str
    parents: tuple
    allow: tuple
    deny: tuple


def matches(rule, action, resource):
    """Return True if ``rule`` covers ``action`` on ``resource``.

    A rule matches when its action is ``*`` or equals ``action``, and its
    resource is ``*``, equals ``resource``, or is a ``prefix/*`` pattern.
    ``prefix/*`` matches descendants (``prefix/...``) but not ``prefix`` itself.
    Malformed rules (non-strings or missing ``:``) never match.
    """
    if not isinstance(rule, str) or not isinstance(action, str) or not isinstance(resource, str):
        return False
    rule_action, sep, rule_resource = rule.partition(":")
    if not sep or rule_action == "" or rule_resource == "":
        return False
    if rule_action not in ("*", action):
        return False
    if rule_resource == "*" or rule_resource == resource:
        return True
    if rule_resource.endswith("/*"):
        # Strip only the trailing wildcard so the required separator remains.
        # "docs/*" therefore requires a resource starting with "docs/".
        return resource.startswith(rule_resource[:-1])
    return False
