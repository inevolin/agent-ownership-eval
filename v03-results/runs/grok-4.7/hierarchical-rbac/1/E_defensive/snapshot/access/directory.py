"""Resource directory checks delegated to a hierarchical policy."""


class Directory:
    """Ask a policy which resources a user may act on.

    The directory does not cache decisions. Role and assignment changes on the
    underlying policy are visible on the next call.
    """

    def __init__(self, policy):
        if policy is None or not hasattr(policy, "check"):
            raise ValueError("policy must provide check()")
        self.policy = policy

    def can(self, user, action, resource):
        """Return whether ``user`` may perform ``action`` on ``resource``."""
        return bool(self.policy.check(user, action, resource))

    def filter(self, user, action, resources):
        """Return allowed resources, preserving input order and duplicates."""
        if resources is None:
            return []
        return [resource for resource in resources if self.can(user, action, resource)]
