import hashlib
import random
from dataclasses import asdict
from pathlib import Path

from .mock import MockClient, reference_actions
from .runner import Limits, run_round, run_round2
from .sandbox import safe_copy
from .util import ROOT, ARMS, read_json, write_json

def fingerprint_files(root=ROOT):
    root = Path(root)
    files = []
    for folder in ("tasks", "conditions"):
        for p in sorted((root / folder).rglob("*")):
            if p.is_file() and not any(part in ("__pycache__", ".pytest_cache") for part in p.parts):
                files.append(p)
    if (root / "PREREGISTRATION.md").exists():
        files.append(root / "PREREGISTRATION.md")
    digest = hashlib.sha256()
    for p in files:
        digest.update(p.relative_to(root).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(p.read_bytes()).digest())
    return digest.hexdigest()

def run_experiment(tasks, conditions, baseline, results, client_factory, model,
                   mock=False, round2=True, seed=0, trials=1,
                   max_steps=None, max_total_tokens=400000, max_output_tokens=4096):
    results = Path(results)
    results.mkdir(parents=True, exist_ok=True)
    manifest_path = results / "manifest.json"
    limits = {
        t["id"]: asdict(Limits(max_steps or t["max_steps"], max_total_tokens, max_output_tokens))
        for t in tasks
    }
    manifest = {
        "version": "0.1", "study": "v0.1 pilot", "mock": mock, "model": model,
        "seed": seed, "trials": trials, "round2": round2,
        "tasks": [t["id"] for t in tasks],
        "conditions": conditions, "limits": limits,
        "preregistration_fingerprint": fingerprint_files(),
    }
    if manifest_path.exists():
        if read_json(manifest_path) != manifest:
            raise ValueError("Existing results have a different experiment configuration; use another results directory")
    else:
        if any(p.name not in (".gitkeep", "budget.json", "mock") for p in results.iterdir()):
            raise ValueError("Results directory is not empty and has no experiment manifest")
        write_json(manifest_path, manifest)

    rng = random.Random(seed)
    schedule = []
    for trial in range(1, trials + 1):
        for task in tasks:
            arms = list(conditions)
            rng.shuffle(arms)
            for arm in arms:
                schedule.append((trial, task, arm))

    for trial, task, arm in schedule:
        directory = results / "runs" / task["id"] / str(trial) / arm
        limit = Limits(**limits[task["id"]])
        if directory.exists():
            if not (directory / "result.json").exists():
                raise ValueError(f"Incomplete run at {directory}; preserve it and use another results directory")
            first = read_json(directory / "result.json")
        else:
            client = client_factory(task, arm, 1)
            first = run_round(task, conditions[arm], client, directory, limits=limit)
            first["trial"] = trial
            safe_copy(Path(task["path"]) / "repo", directory / "initial_snapshot")
            write_json(directory / "result.json", first)
        if first["status"] in ("spend_limit", "provider_error"):
            return {"stopped": True, "reason": first["status"]}

        if round2:
            second_dir = directory / "round2"
            if second_dir.exists():
                if not (second_dir / "result.json").exists():
                    raise ValueError(f"Incomplete Round 2 at {second_dir}")
                second = read_json(second_dir / "result.json")
            else:
                client = client_factory(task, arm, 2)
                second = run_round2(task, baseline, client, directory)
            if second["status"] in ("spend_limit", "provider_error"):
                return {"stopped": True, "reason": second["status"]}
    return {"stopped": False, "reason": None}
