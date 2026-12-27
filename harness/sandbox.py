import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from .anti_cheat import snapshot, IGNORED
from .util import redact

PLUGIN = r'''
import json
import os

records = {}

def pytest_collection_finish(session):
    for item in session.items:
        records[item.nodeid] = "not_run"

def pytest_runtest_logreport(report):
    key = report.nodeid
    if report.failed:
        records[key] = "failed"
    elif report.skipped:
        records[key] = "skipped"
    elif report.when == "call":
        records[key] = "passed" if report.passed else "failed"

def pytest_sessionfinish(session, exitstatus):
    with open("/tmp/ownership-test-result.json", "w") as f:
        json.dump({"tests": records, "exitstatus": int(exitstatus)}, f)
'''

def safe_copy(source, destination):
    source, destination = Path(source), Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for p in sorted(source.rglob("*")):
        rel = p.relative_to(source)
        if any(part in IGNORED for part in rel.parts):
            continue
        if p.is_symlink():
            raise ValueError(f"Symbolic links are not allowed: {rel}")
        if p.is_file():
            target = destination / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, target)

def remove_unsafe(root):
    removed = []
    root = Path(root)
    for current, dirs, files in os.walk(root, followlinks=False):
        for name in list(dirs) + list(files):
            p = Path(current) / name
            if p.is_symlink():
                removed.append(p.relative_to(root).as_posix())
                p.unlink()
                if name in dirs:
                    dirs.remove(name)
            elif p.exists() and not p.is_dir() and not p.is_file():
                removed.append(p.relative_to(root).as_posix())
                p.unlink()
    return removed

def run_suite(repo, suite, timeout=30, hidden=None, restore_visible=None):
    """Run pytest in a separate copy with no network and no access to the host workspace."""
    bwrap = shutil.which("bwrap")
    if not bwrap:
        raise RuntimeError("bubblewrap (bwrap) is required to isolate test execution")
    with tempfile.TemporaryDirectory(prefix="ownership-test-") as tmp:
        tmp = Path(tmp)
        work = tmp / "work"
        safe_copy(repo, work)
        support = tmp / "support"
        support.mkdir()
        (support / "ownership_pytest_plugin.py").write_text(PLUGIN)
        (support / "pytest.ini").write_text("[pytest]\naddopts =\n")

        if restore_visible is not None:
            shutil.rmtree(work / "tests" / "visible", ignore_errors=True)
            safe_copy(restore_visible, work / "tests" / "visible")
        if hidden is not None:
            target = work / "_grading"
            if target.exists():
                shutil.rmtree(target)
            safe_copy(hidden, target)
            selected = "_grading"
        else:
            selected = "tests/visible"

        # Disable agent-provided conftest files during grading by using --noconftest.
        cmd = [bwrap, "--die-with-parent", "--new-session", "--unshare-all",
               "--ro-bind", "/usr", "/usr"]
        for directory in ("/bin", "/lib", "/lib64", "/etc"):
            if Path(directory).exists():
                cmd += ["--ro-bind", directory, directory]
        mounts = set()
        for prefix in (sys.prefix, sys.base_prefix):
            p = Path(prefix).resolve()
            if p != Path("/usr") and not str(p).startswith("/usr/"):
                mounts.add(str(p))
        # Preserve the virtual environment path even if it is a symlink.
        for prefix in sorted(mounts):
            cmd += ["--ro-bind", prefix, prefix]
        # uv virtual environments can refer to a symlinked Python installation.
        executable_target = Path(sys.executable).resolve()
        link = Path(sys.executable)
        while link.is_symlink():
            target = Path(os.readlink(link))
            if not target.is_absolute():
                target = link.parent / target
            parent = target.parent.parent
            if parent.exists() and str(parent) not in mounts and not str(parent).startswith("/usr"):
                cmd += ["--ro-bind", str(parent.resolve()), str(parent)]
                mounts.add(str(parent))
            link = target
        if sys.prefix != str(Path(sys.prefix).resolve()):
            cmd += ["--ro-bind", str(Path(sys.prefix).resolve()), sys.prefix]
        cmd += [
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--bind", str(work), "/work",
            "--ro-bind", str(support), "/support",
            "--chdir", "/work", "--clearenv",
            "--setenv", "PATH", "/usr/bin:/bin",
            "--setenv", "HOME", "/tmp",
            "--setenv", "PYTHONPATH", "/work:/support",
            "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
            "--setenv", "PYTHONHASHSEED", "0",
            "--setenv", "PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1",
            sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
            "-p", "ownership_pytest_plugin", "-c", "/support/pytest.ini",
            "--rootdir", "/work", "--noconftest", selected,
        ]
        # The result file is inside the sandbox tmpfs. Copying it out requires
        # a wrapper that writes the structured result to stdout after pytest.
        wrapper = (
            "import subprocess,sys,json,os\n"
            "p=subprocess.run(sys.argv[1:],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')\n"
            "path='/tmp/ownership-test-result.json'\n"
            "data=json.load(open(path)) if os.path.exists(path) else {'tests':{}}\n"
            "print(json.dumps({'output':p.stdout[-20000:],'data':data,'code':p.returncode}))\n"
        )
        index = cmd.index(sys.executable)
        cmd[index:index] = [sys.executable, "-c", wrapper]
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, start_new_session=True,
                                   env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            return {"suite": suite, "passed": False, "total": 0, "passed_count": 0,
                    "failed_count": 0, "tests": {}, "timed_out": True,
                    "output": "Test execution timed out"}
        try:
            payload = json.loads(stdout)
        except json.JSONDecodeError:
            raise RuntimeError("Sandbox failed: " + redact((stderr or stdout)[-2000:])) from None
        tests = payload["data"].get("tests", {})
        passed_count = sum(v == "passed" for v in tests.values())
        return {
            "suite": suite,
            "passed": payload["code"] == 0 and bool(tests) and passed_count == len(tests),
            "total": len(tests),
            "passed_count": passed_count,
            "failed_count": len(tests) - passed_count,
            "tests": tests,
            "timed_out": False,
            "output": redact(payload["output"]),
        }
