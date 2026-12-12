"""Fixed offline probe set. Report every miss and separate provider runs from local ones."""
import argparse
import json
import os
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


def evaluate(live=False):
    rows = []
    for report, expected in PROBES:
        start = perf_counter()
        result = p.plan([report], {}, [], [], live)
        rows.append(dict(report=report, expected=expected, predicted=result["label"],
                         match=expected == result["label"], engine=result["engine"],
                         ms=round((perf_counter()-start)*1000, 2), tokens=result["tokens"],
                         warning=result.get("warning")))
    correct = sum(r["match"] for r in rows)
    return dict(mode="gemini-requested" if live else "offline", total=len(rows), correct=correct,
                accuracy=correct/len(rows), median_ms=median(r["ms"] for r in rows),
                fallback_count=sum(bool(r["warning"]) and r["engine"]=="Local retrieval" for r in rows),
                reported_tokens=sum(r["tokens"] for r in rows), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Send 20 synthetic probes to Gemini")
    args = parser.parse_args()
    if args.live and not os.getenv("GEMINI_API_KEY"):
        parser.error("Set GEMINI_API_KEY to run a live evaluation.")
    result = evaluate(args.live)
    path = Path("evaluation") / ("live.json" if args.live else "offline.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["mode"], result["correct"], "/", result["total"], "correct")
    for row in result["rows"]:
        if not row["match"]:
            print(row["report"], row["expected"], "->", row["predicted"])
