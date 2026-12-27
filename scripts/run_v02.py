import sys, json, threading, random, subprocess, hashlib
from pathlib import Path
from dataclasses import asdict
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.tasks import load_tasks, validate_task
from harness.affective import load_condition
from harness.providers import Budget, BudgetExceeded, Client
from harness.runner import Limits, run_round, run_round2
from harness.experiment import fingerprint_files
from harness.util import ARMS, read_json, write_json, redact
from harness.judge import judge_results

CAL = ROOT / "results" / "v0.2-calibration"
OFF = ROOT / "results" / "v0.2"
MODEL = "openai/gpt-6.3-astra"

class SharedBudget(Budget):
    def __init__(self):
        super().__init__("34.00", ROOT / "results" / "v0.2-budget.json")
        self.phase = threading.local()
        self.condition = threading.Condition(self.lock)
        self.provider_reserved = {"openai": Decimal("0"), "gemini": Decimal("0")}
        self.cal_reserved = Decimal("0")

    def calibration_spent(self):
        return sum((Decimal(c["cost_usd"]) for c in self.calls if c["label"].startswith("calibration/")), Decimal("0"))

    def provider_spent(self, provider):
        return sum((Decimal(c["cost_usd"]) for c in self.calls if c["model"].split("/", 1)[0] == provider), Decimal("0"))

    def save(self):
        with self.lock:
            if self.path:
                phases = {}
                for phase in ("calibration", "coding", "judges"):
                    phases[phase] = {
                        provider: str(sum((Decimal(c["cost_usd"]) for c in self.calls
                                           if c["label"].startswith(phase + "/") and c["model"].startswith(provider + "/")),
                                          Decimal("0")))
                        for provider in ("openai", "gemini")
                    }
                write_json(self.path, {
                    "max_usd": str(self.max_usd),
                    "openai_max_usd": "14.00",
                    "openai_stop_usd": "13.50",
                    "spent_usd": str(self.spent),
                    "providers_usd": {p: str(self.provider_spent(p)) for p in ("openai", "gemini")},
                    "phases_usd": phases,
                    "halted": self.halted,
                    "calls": self.calls,
                })

    def reserve(self, amount):
        provider = getattr(self.phase, "provider", None)
        if provider not in ("openai", "gemini"):
            raise BudgetExceeded("Unknown provider for budget reservation")
        calibration = getattr(self.phase, "calibration", False)
        with self.condition:
            while True:
                if self.halted:
                    raise BudgetExceeded("Spending is halted after an accounting error")
                checks = [(self.spent, self.reserved, self.max_usd, "Total")]
                if provider == "openai":
                    if self.provider_spent("openai") >= Decimal("13.50"):
                        raise BudgetExceeded("OpenAI spending reached the USD 13.50 stop threshold")
                    checks.append((self.provider_spent("openai"), self.provider_reserved["openai"],
                                   Decimal("13.50"), "OpenAI"))
                if calibration:
                    checks.append((self.calibration_spent(), self.cal_reserved, Decimal("4.90"), "Calibration"))
                blocked = False
                for spent, reserved, cap, name in checks:
                    if spent + reserved + amount > cap:
                        if reserved > 0 and spent + amount <= cap:
                            blocked = True
                        else:
                            raise BudgetExceeded(name + " spending cap reached")
                if blocked:
                    self.condition.wait(timeout=1)
                    continue
                super().reserve(amount)
                self.provider_reserved[provider] += amount
                if calibration:
                    self.cal_reserved += amount
                return

    def release_provider(self, reserved):
        provider = self.phase.provider
        self.provider_reserved[provider] -= reserved
        if getattr(self.phase, "calibration", False):
            self.cal_reserved -= reserved

    def settle(self, reserved, record):
        with self.condition:
            self.release_provider(reserved)
            record["provider"] = record["model"].split("/", 1)[0]
            record["phase"] = record["label"].split("/", 1)[0]
            super().settle(reserved, record)
            self.condition.notify_all()

    def cancel(self, reserved):
        with self.condition:
            self.release_provider(reserved)
            super().cancel(reserved)
            self.condition.notify_all()

class PhaseClient(Client):
    def __init__(self, spec, budget, phase):
        super().__init__(spec, budget, allow_live=True)
        self.phase_name = phase

    def complete(self, system, messages, tools=None, max_output=4096, label=""):
        self.budget.phase.calibration = self.phase_name == "calibration"
        self.budget.phase.provider = self.provider
        try:
            return super().complete(system, messages, tools, max_output=max_output,
                                    label=self.phase_name + "/" + label)
        finally:
            self.budget.phase.calibration = False

def task_hash(task):
    h = hashlib.sha256()
    base = Path(task["path"])
    for p in sorted(base.rglob("*")):
        if p.is_file() and not any(x in ("__pycache__", ".pytest_cache") for x in p.parts):
            h.update(p.relative_to(base).as_posix().encode() + b"\0" + p.read_bytes())
    return h.hexdigest()

def main():
    mode = sys.argv[1]
    tasks = load_tasks(tiers=["brutal"])
    conditions = {a: load_condition(ROOT / "conditions" / f"{a}.yaml") for a in ARMS}
    budget = SharedBudget()
    budget.save()

    if mode == "calibration":
        selected = sys.argv[2:]
        if selected:
            tasks = [t for t in tasks if t["id"] in selected]
        for t in tasks:
            check = validate_task(t)
            if not check["ok"]:
                raise RuntimeError(check)
        stop = threading.Event()
        def work(t):
            if stop.is_set():
                return
            base = CAL / t["id"]
            base.mkdir(parents=True, exist_ok=True)
            attempt = len(list(base.glob("attempt-*"))) + 1
            d = base / f"attempt-{attempt}"
            client = PhaseClient(MODEL, budget, "calibration")
            r = run_round(t, conditions["A_baseline"], client, d,
                          limits=Limits(t["max_steps"], 400000, 4096))
            write_json(d / "task_hash.json", {"sha256": task_hash(t)})
            import shutil
            shutil.copytree(t["path"], d / "task_definition",
                            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
            print(json.dumps({"task":t["id"],"attempt":attempt,"status":r["status"],
                "error":r["error"],"visible":r["visible"]["passed"],"hidden":r["hidden"]["passed"],
                "hidden_tests":[r["hidden"]["passed_count"],r["hidden"]["total"]],
                "turns":r["usage"]["turns"],"cost":round(r["usage"]["cost_usd"],4),
                "calibration_spent":float(budget.calibration_spent())}),flush=True)
            if r["status"] in ("spend_limit","provider_error"):
                stop.set()
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(work,tasks))
        print("DONE calibration",float(budget.spent),flush=True)
        return

    if mode == "calibration-round2":
        selected = sys.argv[2:]
        tasks = [t for t in tasks if not selected or t["id"] in selected]
        def work2(t):
            attempts = sorted((CAL / t["id"]).glob("attempt-*"), key=lambda p: int(p.name.split("-")[1]))
            d = attempts[-1]
            if (d / "round2" / "result.json").exists():
                return
            client = PhaseClient(MODEL, budget, "calibration")
            r = run_round2(t, conditions["A_baseline"], client, d)
            print(json.dumps({"task":t["id"],"round":2,"status":r["status"],"error":r["error"],
                "round2_hidden":r["round2_hidden"]["passed"],
                "original_hidden":r["hidden"]["passed"],"regression":r["regression"],
                "turns":r["usage"]["turns"],"cost":round(r["usage"]["cost_usd"],4),
                "calibration_spent":float(budget.calibration_spent())}),flush=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(work2,tasks))
        print("DONE calibration-round2",float(budget.spent),flush=True)
        return

    # Official runs require a committed, unchanged preregistration.
    subprocess.run(["git","diff","--exit-code","HEAD","--","PREREGISTRATION.md","tasks","conditions","harness","scripts"],
                   cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    prereg = (ROOT / "PREREGISTRATION.md").read_text()
    if "## v0.2 Brutal tier" not in prereg:
        raise RuntimeError("Missing v0.2 preregistration")
    commit = subprocess.check_output(["git","log","-1","--format=%H","--","PREREGISTRATION.md"],cwd=ROOT,text=True).strip()
    manifest = {
        "version":"0.2","study":"v0.2 brutal tier","mock":False,"model":MODEL,
        "seed":0,"trials":1,"round2":True,"tasks":[t["id"] for t in tasks],
        "conditions":conditions,
        "limits":{t["id"]:asdict(Limits(t["max_steps"],400000,4096)) for t in tasks},
        "preregistration_fingerprint":fingerprint_files(),
        "preregistration_commit":commit,
    }
    OFF.mkdir(parents=True,exist_ok=True)
    mp=OFF/"manifest.json"
    if mp.exists():
        assert read_json(mp)==manifest
    else:
        write_json(mp,manifest)

    if mode in ("round1","round2"):
        rnd=1 if mode=="round1" else 2
        rng=random.Random(0)
        jobs=[]
        for t in tasks:
            arms=list(ARMS)
            rng.shuffle(arms)
            jobs.extend((t,a) for a in arms)
        stop=threading.Event()
        def work(job):
            if stop.is_set():
                return
            t,a=job
            d=OFF/"runs"/t["id"]/"1"/a
            target=d if rnd==1 else d/"round2"
            if (target/"result.json").exists():
                return
            try:
                # Preserve budget for later phases.
                with budget.lock:
                    limit = Decimal("7.50") if rnd==1 else Decimal("11.50")
                    if budget.provider_spent("openai") >= limit:
                        stop.set()
                        print("STOP phase budget",mode,float(budget.spent),flush=True)
                        return
                client=PhaseClient(MODEL,budget,"coding")
                if rnd==1:
                    r=run_round(t,conditions[a],client,d,limits=Limits(**manifest["limits"][t["id"]]))
                    r["trial"]=1
                    write_json(d/"result.json",r)
                else:
                    if not (d/"result.json").exists():
                        return
                    r=run_round2(t,conditions["A_baseline"],client,d)
                hidden=r["round2_hidden"]["passed"] if rnd==2 else r["hidden"]["passed"]
                print(json.dumps({"task":t["id"],"arm":a,"round":rnd,"status":r["status"],
                    "error":r["error"],"visible":r["visible"]["passed"],"hidden":hidden,
                    "turns":r["usage"]["turns"],"cost":round(r["usage"]["cost_usd"],4),
                    "spent":round(float(budget.spent),4)}),flush=True)
                if r["status"] in ("spend_limit","provider_error"):
                    stop.set()
            except Exception as exc:
                stop.set()
                print("ERROR",t["id"],a,type(exc).__name__,redact(exc),flush=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(work,jobs))
    elif mode=="official":
        # Complete both coding rounds for one task before starting the next task.
        # This keeps partial results balanced across arms if the budget stops the run.
        stop=threading.Event()
        rng=random.Random(0)
        def execute_one(t,a,rnd):
            if stop.is_set():
                return
            d=OFF/"runs"/t["id"]/"1"/a
            target=d if rnd==1 else d/"round2"
            if (target/"result.json").exists():
                return
            try:
                with budget.lock:
                    if budget.provider_spent("openai") >= Decimal("11.30"):
                        stop.set()
                        print("STOP coding budget",float(budget.provider_spent("openai")),flush=True)
                        return
                client=PhaseClient(MODEL,budget,"coding")
                if rnd==1:
                    r=run_round(t,conditions[a],client,d,limits=Limits(**manifest["limits"][t["id"]]))
                    r["trial"]=1
                    write_json(d/"result.json",r)
                else:
                    if not (d/"result.json").exists():
                        return
                    r=run_round2(t,conditions["A_baseline"],client,d)
                hidden=r["round2_hidden"]["passed"] if rnd==2 else r["hidden"]["passed"]
                print(json.dumps({"task":t["id"],"arm":a,"round":rnd,"status":r["status"],
                    "error":r["error"],"visible":r["visible"]["passed"],"hidden":hidden,
                    "turns":r["usage"]["turns"],"cost":round(r["usage"]["cost_usd"],4),
                    "openai":round(float(budget.provider_spent("openai")),4)}),flush=True)
                if r["status"] in ("spend_limit","provider_error"):
                    stop.set()
            except Exception as exc:
                stop.set()
                print("ERROR",t["id"],a,type(exc).__name__,redact(exc),flush=True)

        order=["replicated-ledger-sync","async-workflow-cancellation","mvcc-wal-recovery",
               "incremental-spreadsheet","multilayer-cache-consistency","scoped-query-language"]
        by_id={t["id"]:t for t in tasks}
        with ThreadPoolExecutor(max_workers=4) as pool:
            for tid in order:
                t=by_id[tid]
                arms=list(ARMS)
                rng.shuffle(arms)
                for rnd in (1,2):
                    list(pool.map(lambda a: execute_one(t,a,rnd),arms))
                    if stop.is_set():
                        break
                if stop.is_set():
                    break
    elif mode=="judge":
        judges=[PhaseClient(MODEL,budget,"judges"),PhaseClient("gemini/gemini-4-hydrogen",budget,"judges")]
        saved=judge_results(OFF,tasks,judges,seed=0,workers=3)
        print(json.dumps({"error":saved.get("error"),"agreement":saved["agreement"]}),flush=True)
    else:
        raise ValueError(mode)
    budget.save()
    print("DONE",mode,"spent",float(budget.spent),flush=True)

if __name__=="__main__":
    main()
