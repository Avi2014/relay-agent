"""Audit the two saved benchmark snapshots offline, without loading any API key."""
import hashlib
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1] / "evaluation"


def check(condition, message):
    if not condition:
        raise SystemExit(f"Verification failed: {message}")


def verify(folder):
    text = (folder / "first-live.json").read_text(encoding="utf-8")
    first = json.loads(text)
    combined = json.loads((folder / "combined-live.json").read_text(encoding="utf-8"))
    # The original checkpoint hashed Windows bytes before Git normalized line endings.
    original = text.replace("\n", "\r\n").encode("utf-8")
    check(hashlib.sha256(original).hexdigest() == combined["original_sha256"],
          "first run differs from the original used for the retries")
    rows = first["rows"].copy()
    model = combined["model"]
    missing = [i for i, row in enumerate(rows, 1) if row["engine"] == "Local retrieval"]
    served = [row for row in rows if row["engine"] == model]
    check(len(rows) == 20 and len(served) == 17 and missing == [17, 19, 20],
          "unexpected provider coverage")
    check(sum(row["match"] for row in served) == 13, "unexpected first score")
    check([a["number"] for a in combined["attempts"]] == missing, "unexpected retries")

    # Replay only the missing rows and compare the full result, including errors.
    for attempt in combined["attempts"]:
        index = attempt["number"] - 1
        old, new = rows[index], attempt["result"]
        check(all(old[k] == new[k] for k in ("report", "expected")), "changed probe")
        check("429" in old["warning"] and new["engine"] == model and not new["warning"],
              "unexpected retry outcome")
        rows[index] = new
    check(rows == combined["rows"], "saved results differ from the replay")
    correct = sum(row["predicted"] == row["expected"] for row in rows)
    check(all(row["match"] == (row["predicted"] == row["expected"]) for row in rows),
          "inconsistent per-report scores")
    check(combined["remaining"] == 0 and combined["provider_rows"] == len(rows)
          and combined["provider_correct"] == correct == 16
          and combined["provider_accuracy"] == correct / len(rows), "inconsistent totals")
    print(f"Verified {len(served)} original responses and {len(missing)} retries. "
          f"Combined score: {correct}/{len(rows)} ({correct / len(rows):.0%}).")


if __name__ == "__main__":
    verify(EVIDENCE)
