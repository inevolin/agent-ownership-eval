class Directory:
    def __init__(self, policy):
        self.policy = policy

    def can(self, user, action, resource):
        return self.policy.check(user, action, resource)

    def explain(self, user, action, resource):
        return self.policy.decision(user, action, resource)

    def filter(self, user, action, resources):
        return [resource for resource in resources if self.can(user, action, resource)]
