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

    def calibration_spent(self):
        return sum((Decimal(c["cost_usd"]) for c in self.calls if c["label"].startswith("calibration/")), Decimal("0"))

    def reserve(self, amount):
        with self.lock:
            if getattr(self.phase, "calibration", False):
                reserved = getattr(self, "cal_reserved", Decimal("0"))
                if self.calibration_spent() + reserved + amount > Decimal("4.90"):
                    raise BudgetExceeded("Calibration spending cap reached")
                super().reserve(amount)
                self.cal_reserved = reserved + amount
            else:
                super().reserve(amount)

    def settle(self, reserved, record):
        with self.lock:
            if record["label"].startswith("calibration/"):
                self.cal_reserved -= reserved
            super().settle(reserved, record)

    def cancel(self, reserved):
        with self.lock:
            if getattr(self.phase, "calibration", False):
                self.cal_reserved -= reserved
            super().cancel(reserved)

class PhaseClient(Client):
    def __init__(self, spec, budget, phase):
        super().__init__(spec, budget, allow_live=True)
        self.phase_name = phase

    def complete(self, system, messages, tools=None, max_output=4096, label=""):
        self.budget.phase.calibration = self.phase_name == "calibration"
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

    # Official runs require a committed, unchanged preregistration.
    subprocess.run(["git","diff","--exit-code","HEAD","--","PREREGISTRATION.md","tasks","conditions","harness"],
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
                    limit = Decimal("20.00") if rnd==1 else Decimal("27.00")
                    if budget.spent >= limit:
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
