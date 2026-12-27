import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .affective import load_condition
from .experiment import run_experiment, fingerprint_files
from .judge import judge_results
from .mock import MockClient, reference_actions
from .providers import Budget, Client, load_pricing, parse_model
from .tasks import load_tasks, validate_task
from .util import ROOT, ARMS, TIERS, read_json, redact

def parser():
    p = argparse.ArgumentParser(prog="ownership-eval", description="Compare coding-agent ownership and affective-state conditions.")
    p.add_argument("--root", type=Path, default=Path.cwd(), help="Evaluation repository directory")
    sub = p.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate-tasks", help="Validate starter tasks and reference solutions for both rounds")
    v.add_argument("--task", action="append", dest="tasks")
    v.add_argument("--workers", type=int, default=4)

    r = sub.add_parser("run", help="Run the four-arm experiment and inherited Round 2")
    r.add_argument("--model", help="Base model as provider/model")
    r.add_argument("--task", action="append", dest="tasks")
    r.add_argument("--tier", action="append", choices=TIERS, dest="tiers")
    r.add_argument("--condition", action="append", dest="conditions", help="Condition id; repeat to select several")
    r.add_argument("--results", type=Path)
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--trials", type=int, default=1)
    r.add_argument("--max-steps", type=int)
    r.add_argument("--max-total-tokens", type=int, default=400000)
    r.add_argument("--max-output-tokens", type=int, default=4096)
    r.add_argument("--skip-round2", action="store_true")
    r.add_argument("--plan", action="store_true", help="Show the planned run without executing it")

    j = sub.add_parser("judge", help="Run two blind judges in both presentation orders")
    j.add_argument("--judges", nargs=2, metavar=("JUDGE1", "JUDGE2"))
    j.add_argument("--results", type=Path)
    j.add_argument("--seed", type=int, default=0)
    j.add_argument("--all-pairs", action="store_true", help="Judge all pairs instead of baseline versus each treatment")
    j.add_argument("--keep-comments", action="store_true", help="Show comments to judges instead of stripping them")

    for command in (r, j):
        mode = command.add_mutually_exclusive_group()
        mode.add_argument("--mock", action="store_true", help="Use local mock models at USD 0")
        mode.add_argument("--live", action="store_true", help="Allow paid API calls after approval")
        command.add_argument("--max-usd", type=str, help="Shared spending cap for the experiment and its judges")
        command.add_argument("--pricing", type=Path, help="Optional YAML pricing table")

    report = sub.add_parser("report", help="Generate summary files and charts")
    report.add_argument("--results", type=Path)
    return p

def _results(args, root):
    if args.results:
        return args.results.resolve()
    if getattr(args, "mock", False):
        return root / "results" / "mock"
    return root / "results"

def _live_budget(args, root, results):
    if args.max_usd is None:
        raise ValueError("Live execution requires --max-usd")
    budget = Budget(args.max_usd, results / "budget.json")
    if budget.max_usd <= 0:
        raise ValueError("Live execution requires a positive --max-usd")
    prereg = root / "PREREGISTRATION.md"
    if not prereg.exists():
        raise ValueError("Missing PREREGISTRATION.md")
    # Require the preregistration, tasks, and conditions to be committed before live calls.
    try:
        status = subprocess.run(
            ["git", "status", "--porcelain", "--", "PREREGISTRATION.md", "tasks", "conditions", "harness"],
            cwd=root, text=True, capture_output=True, check=True,
        ).stdout
        tracked = subprocess.run(
            ["git", "ls-files", "--error-unmatch", "PREREGISTRATION.md"],
            cwd=root, text=True, capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError):
        raise ValueError("Live execution requires a committed git repository") from None
    if status.strip() or tracked.returncode != 0:
        raise ValueError("Commit the preregistration, tasks, conditions, and harness before live execution")
    manifest = results / "manifest.json"
    if manifest.exists() and read_json(manifest)["preregistration_fingerprint"] != fingerprint_files():
        raise ValueError("The preregistration, tasks, or conditions changed since this experiment started")
    return budget

def main(argv=None):
    args = parser().parse_args(argv)
    root = args.root.resolve()
    try:
        if args.command == "validate-tasks":
            tasks = load_tasks(root / "tasks", selected=args.tasks)
            if not tasks:
                raise ValueError("No tasks found")
            with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
                checks = list(pool.map(validate_task, tasks))
            for check in checks:
                print(f"{'OK' if check['ok'] else 'FAIL'} {check['tier']}/{check['id']}")
                for error in check["errors"]:
                    print("  " + error)
            return 0 if all(c["ok"] for c in checks) else 1

        results = _results(args, root)
        if args.command == "report":
            from .report import generate_report
            summary = generate_report(results)
            print(f"Report written to {results / 'report.md'}")
            if not summary["measured"]:
                print("Live evaluation results: not measured")
            return 0

        tiers = getattr(args, "tiers", None)
        if args.command == "run" and not tiers and not getattr(args, "tasks", None):
            # Preserve the default v0.1 task set. Select v0.2 with --tier brutal.
            tiers = ["easy", "medium", "hard"]
        tasks = load_tasks(root / "tasks", selected=getattr(args, "tasks", None), tiers=tiers)
        if args.command == "run":
            available = {}
            for path in sorted((root / "conditions").glob("*.yaml")):
                condition = load_condition(path)
                if condition["id"] in available:
                    raise ValueError("Duplicate condition id")
                available[condition["id"]] = condition
            selected = args.conditions or list(ARMS)
            if len(selected) != len(set(selected)):
                raise ValueError("Duplicate selected conditions")
            unknown = set(selected) - set(available)
            if unknown:
                raise ValueError("Unknown conditions: " + ", ".join(sorted(unknown)))
            conditions = {name: available[name] for name in selected}
            if not tasks or args.trials <= 0:
                raise ValueError("Select at least one task and a positive number of trials")
            if args.plan:
                count = len(tasks) * len(conditions) * args.trials
                print(f"v0.1 pilot: {len(tasks)} tasks, {len(conditions)} arms, {args.trials} trial(s)")
                print(f"Round 1 runs: {count}; Round 2 runs: {0 if args.skip_round2 else count}")
                print(f"Default judge calls: {len(tasks) * max(0, len(set(conditions) - {'A_baseline'})) * args.trials * 4 if 'A_baseline' in conditions else 0}")
                print("No model calls made.")
                return 0

        if not args.mock and not args.live:
            raise ValueError("Choose --mock for a free local run or --live after approving paid calls")

        manifest_path = results / "manifest.json"
        if manifest_path.exists():
            manifest = read_json(manifest_path)
            if bool(manifest["mock"]) != bool(args.mock):
                raise ValueError("Cannot mix mock and live results")

        pricing = load_pricing(args.pricing)
        if args.mock:
            budget = Budget(0, results / "budget.json")
        else:
            budget = _live_budget(args, root, results)

        if args.command == "run":
            model = "mock/agent" if args.mock else args.model
            if not model:
                raise ValueError("Live execution requires --model")
            provider, _ = parse_model(model)
            if not args.mock:
                if provider == "mock":
                    raise ValueError("Use --mock with mock models")
                Client(model, budget, pricing, allow_live=True).preflight()

            def factory(task, arm, round_number):
                if args.mock:
                    return MockClient(model, budget, reference_actions(task, round_number, arm))
                return Client(model, budget, pricing, allow_live=True)

            budget.save()
            outcome = run_experiment(
                tasks, conditions, available["A_baseline"], results, factory, model,
                mock=args.mock, round2=not args.skip_round2, seed=args.seed,
                trials=args.trials, max_steps=args.max_steps,
                max_total_tokens=args.max_total_tokens, max_output_tokens=args.max_output_tokens,
            )
            print(f"Results saved to {results}")
            print(f"Recorded cost: USD {budget.spent:.4f}")
            if outcome["stopped"]:
                print(f"Stopped: {outcome['reason']}")
                return 2
            return 0

        if args.command == "judge":
            if not manifest_path.exists():
                raise ValueError("No experiment manifest found")
            if args.mock:
                judges = [MockClient(f"mock/judge-{i}", budget, judge=True) for i in (1, 2)]
            else:
                if not args.judges:
                    raise ValueError("Live judging requires --judges with two different models")
                if any(parse_model(spec)[0] == "mock" for spec in args.judges):
                    raise ValueError("Live judging cannot use mock models")
                judges = [Client(spec, budget, pricing, allow_live=True) for spec in args.judges]
                for judge in judges:
                    judge.preflight()
            saved = judge_results(results, tasks, judges, seed=args.seed,
                                  all_pairs=args.all_pairs, strip_comments=not args.keep_comments)
            print(f"Judgments saved to {results / 'judgments.json'}")
            print(f"Recorded cost: USD {budget.spent:.4f}")
            if saved.get("error"):
                print("Stopped: " + saved["error"])
                return 2
            return 0
    except (ValueError, OSError, RuntimeError, KeyError) as exc:
        print("Error: " + redact(exc), file=sys.stderr)
        return 1
    return 1

if __name__ == "__main__":
    raise SystemExit(main())
