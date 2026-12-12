"""Bounded tools. Only trusted fixture files and reviewed query templates can run."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from sandbox import collections_app as service

BASE = Path(__file__).parent / "sandbox"
POSTED = service.QUERY + " AND state = 'posted'"
# A second hypothesis deliberately tests a common but unsafe simplification.
DISTINCT = POSTED.replace("SUM(amount)", "SUM(DISTINCT amount)")


def git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return subprocess.run(["git", "-c", "user.name=Relay Sandbox", "-c",
                           "user.email=relay@example.invalid", *args], cwd=repo,
                          env=env, check=True, capture_output=True, text=True,
                          timeout=10).stdout.strip()


def checks(repo, region):
    # Isolated interpreter ignores site/user paths. Only this trusted checkout is added.
    entry = "import sys, runpy;sys.path.insert(0,'.');runpy.run_path('checks.py',run_name='__main__')"
    result = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", entry,
                             "Totals.test_" + region, "Totals.test_empty"],
                            cwd=repo, capture_output=True, text=True, timeout=8)
    return {"pass": result.returncode == 0, "output": result.stderr[-1600:]}


def investigate(root, region):
    if region not in service.LEDGER:
        raise ValueError("Unknown sandbox region")
    evidence = service.dashboard(region)
    repo = Path(tempfile.mkdtemp(prefix="review-", dir=root))
    for name in ("collections_app.py", "checks.py"):
        shutil.copyfile(BASE / name, repo / name)
    git(repo, "init", "-b", "main")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "Reproduce dashboard against settlement ledger")
    git(repo, "switch", "-c", "fix/posted-totals")
    result = {"repository": repo.name, "api": evidence, "base": checks(repo, region),
              "source": service.QUERY, "attempts": [], "ready": False}
    if result["base"]["pass"] or evidence["total"] == evidence["ledger"]:
        result["finding"] = "No reproducible discrepancy. Request a fresh sample."
        return result
    path = repo / "collections_app.py"
    original = path.read_text(encoding="utf-8")
    for query, hypothesis in [(POSTED, "Exclude pending and void entries"),
                              (DISTINCT, "Check if distinct amounts remove replayed events")]:
        changed = original.replace('QUERY = "' + service.QUERY + '"', 'QUERY = "' + query + '"')
        # Keep the review focused on the SQL change even on Windows checkouts.
        newline = "\r\n" if b"\r\n" in path.read_bytes() else "\n"
        path.write_text(changed, encoding="utf-8", newline=newline)
        run = checks(repo, region)
        result["attempts"].append({"hypothesis": hypothesis, "query": query, **run})
        if run["pass"]:
            git(repo, "commit", "-am", hypothesis)
            result.update(ready=True, head=git(repo, "rev-parse", "HEAD"),
                          diff=git(repo, "diff", "-U1", "main...HEAD"),
                          finding="Unfiltered rows inflated the total. Scoped checks pass. "
                                  "South replay handling remains outside this review.")
            break
    if not result["ready"]:
        git(repo, "restore", "collections_app.py")
        result["finding"] = ("Filtering left a replay. Distinct amounts also dropped a valid "
                             "payment. Reconcile by payment ID with engineering. Changes discarded.")
    return result


def merge(root, review):
    repo = Path(root) / review["repository"]
    head = review["head"]
    if git(repo, "rev-parse", "fix/posted-totals") != head or git(repo, "status", "--porcelain"):
        raise ValueError("Checkout changed. Investigate again.")
    git(repo, "switch", "main")
    git(repo, "merge", "--ff-only", head)
    return checks(repo, review["api"]["region"])
