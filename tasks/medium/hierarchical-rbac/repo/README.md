# Resolve hierarchical permissions with deny overrides

Fix the hierarchical access control package.

- Policy.add_role(name, parents=(), allow=(), deny=()) defines a role. Duplicate role names raise ValueError. Parents may be defined later; unknown parents are ignored until defined.
- Policy.assign(user, role) assigns a role to a user. Users may have several roles. Unknown assigned roles grant nothing.
- Permission strings are "action:resource". A rule matches when its action equals the requested action or is "*", and its resource equals the requested resource or is "*". A resource ending in "/*" matches that prefix and all descendants, but not the prefix itself: "read:docs/*" matches "read:docs/a" and "read:docs/a/b", not "read:docs".
- A user is allowed only if at least one inherited or direct allow rule matches and no inherited or direct deny rule matches. Deny always wins.
- Role inheritance may contain cycles and shared ancestors. Traversal must terminate and still collect all rules.
- Directory.can(user, action, resource) delegates to the policy. Directory.filter(user, action, resources) returns allowed resources in input order.
- Changes to roles or assignments must be reflected immediately in later checks.
