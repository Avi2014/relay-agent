"""Fixed offline probe set. Report every miss and separate provider runs from local ones."""
import argparse
import json
import os
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter
import planner as p

PROBES = [
    ("Dashboard has incorrect totals for our team", p.BUG),
    ("Payments doubled on the statement", p.BUG),
    ("Customers never receive the login code", p.BUG),
    ("My app freezes every morning", p.BUG),
    ("Nothing happens when I press save", p.BUG),
    ("Build an export option for weekly data", p.NEW),
    ("We want the ability to download invoices", p.NEW),
    ("Introduce a summary for each customer", p.NEW),
    ("Could we have a calendar?", p.NEW),
    ("Reduce the time spent on the existing queue", p.ENH),
    ("Improve our search filter", p.ENH),
    ("Make the current dashboard faster", p.ENH),
    ("Please enhance performance of the existing view", p.ENH),
    ("Reset my account settings", p.OPS),
    ("Enable access for my team", p.OPS),
    ("Configure a role for analysts", p.OPS),
    ("Please help", p.UNKNOWN),
    ("Something seems odd", p.UNKNOWN),
    ("The widget", p.UNKNOWN),
    ("I have a question", p.UNKNOWN),
]


def evaluate(live=False, probes=PROBES):
    rows = []
    for report, expected in probes:
        start = perf_counter()
        result = p.plan([report], {}, [], [], live)
        rows.append(dict(report=report, expected=expected, predicted=result["label"],
                         match=expected == result["label"], engine=result["engine"],
                         ms=round((perf_counter()-start)*1000, 2), tokens=result["tokens"],
                         warning=result.get("warning")))
    correct = sum(r["match"] for r in rows)
    # A fallback is useful in the app, but cannot demonstrate provider quality.
    served = [r for r in rows if r["engine"] == p.MODEL]
    matched = sum(r["match"] for r in served)
    return dict(mode="gemini-requested" if live else "offline", total=len(rows), correct=correct,
                accuracy=correct/len(rows), median_ms=median(r["ms"] for r in rows),
                p95_ms=sorted(r["ms"] for r in rows)[ceil(.95*len(rows))-1],
                fallback_count=len(rows)-len(served) if live else 0,
                provider_rows=len(served), provider_accuracy=matched/len(served) if served else None,
                reported_tokens=sum(r["tokens"] for r in rows), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Send 20 synthetic probes to Gemini")
    mode.add_argument("--challenge", action="store_true", help="Use separate offline cases")
    args = parser.parse_args()
    if args.live and not os.getenv("GEMINI_API_KEY"):
        from getpass import getpass
        os.environ["GEMINI_API_KEY"] = getpass("Gemini key (hidden): ").strip()
        if not os.environ["GEMINI_API_KEY"]:
            parser.error("A Gemini key is required.")
    probes = json.loads(Path("evaluation/challenge.json").read_text()) if args.challenge else PROBES
    result = evaluate(args.live, probes)
    name = "live" if args.live else "challenge-results" if args.challenge else "offline"
    path = Path("evaluation") / (name + ".json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["mode"], result["correct"], "/", result["total"], "correct")
    for row in result["rows"]:
        if not row["match"]:
            print(row["report"], row["expected"], "->", row["predicted"])
    if args.live:
        print("Provider responses:", result["provider_rows"], "Fallbacks:", result["fallback_count"])
        print("Provider-only accuracy:", result["provider_accuracy"])
        if result["fallback_count"]:
            raise SystemExit("Incomplete provider run. Check the warning fields in evaluation/live.json.")
