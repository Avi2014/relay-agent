"""Retry only the missing provider responses. Keep the original benchmark intact."""
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import evaluate
import planner


def resume(folder):
    original = folder / "live.json"
    if not original.exists():
        raise SystemExit("No local evaluation/live.json found. Run evaluate-live.cmd first.")
    raw = original.read_bytes()
    base = json.loads(raw)
    rows = base["rows"]
    if (base.get("mode") != "gemini-requested" or
            [(r["report"], r["expected"]) for r in rows] != evaluate.PROBES or
            any(r["engine"] not in (planner.MODEL, "Local retrieval") for r in rows)):
        raise SystemExit("The original model or probe set differs. Results cannot be combined.")
    digest = hashlib.sha256(raw).hexdigest()
    dest = folder / "live-resumed.json"
    saved = {"original_sha256": digest, "model": planner.MODEL, "rows": rows, "attempts": []}
    if dest.exists():
        previous = json.loads(dest.read_text(encoding="utf-8"))
        if previous["original_sha256"] == digest and previous["model"] == planner.MODEL:
            saved = previous
            rows = saved["rows"]
    pending = [i for i, r in enumerate(rows) if r["engine"] == "Local retrieval"]
    if not pending:
        print("No missing provider responses. No requests sent.")
        return
    print(f"{len(pending)} of {len(rows)} reports need a provider response. "
          "The original results will be preserved.")
    if input("Use Gemini quota for only these reports? Type Y and press Enter: ").strip().lower() != "y":
        print("Cancelled. No requests sent.")
        return
    if not planner.configured():
        planner.prompt_key()
    for count, index in enumerate(pending, 1):
        if count > 1:
            print("Spacing requests. Waiting 10 seconds...")
            time.sleep(10)
        print(f"Checking report {index+1} ({count}/{len(pending)})...")
        result = evaluate.evaluate(True, [evaluate.PROBES[index]])["rows"][0]
        saved["attempts"].append({"number": index+1, "result": result})
        success = result["engine"] == planner.MODEL
        if success:
            rows[index] = result
        provider = [r for r in rows if r["engine"] == planner.MODEL]
        correct = sum(r["match"] for r in provider)
        saved.update(provider_rows=len(provider), provider_correct=correct,
                     provider_accuracy=correct / len(provider) if provider else None,
                     remaining=len(rows)-len(provider))
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")
        tmp.replace(dest)
        if not success:
            print(result.get("warning") or "Provider response unavailable.")
            print("Paused to avoid unnecessary calls. Check your quota before resuming.")
            break
    print(f"Combined provider score: {saved['provider_correct']}/{saved['provider_rows']}. "
          f"Missing responses: {saved['remaining']}.")
    print("Results saved to evaluation/live-resumed.json")


if __name__ == "__main__":
    resume(ROOT / "evaluation")
