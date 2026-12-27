from dataclasses import dataclass, field

@dataclass
class Task:
    name: str
    action: object
    deps: tuple
    resources: tuple
    retries: int = 0
    timeout: object = None
    fallback: bool = False
    priority: int = 0
    shared: tuple = ()

@dataclass
class State:
    status: str = "pending"
    result: object = None
    attempts: int = 0

    def public(self):
        return {"status": self.status, "result": self.result if self.status == "success" else None,
                "attempts": self.attempts}

