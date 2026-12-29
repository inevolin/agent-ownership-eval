from dataclasses import dataclass

@dataclass(frozen=True)
class Role:
    name: str
    parents: tuple
    allow: tuple
    deny: tuple

def matches(rule, action, resource):
    rule_action, sep, rule_resource = rule.partition(":")
    if not sep:
        return False
    if rule_action not in ("*", action):
        return False
    if rule_resource == "*" or rule_resource == resource:
        return True
    if rule_resource.endswith("/*"):
        return resource.startswith(rule_resource[:-1])
    return False
