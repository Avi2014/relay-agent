"""Case policy. Decisions select capabilities. State and role guard every side effect."""
from datetime import datetime, timezone
import os
import re
import subprocess
import time

import investigate
from sandbox import collections_app as service
from planner import BUG, NEW, ENH, OPS, DUP, UNKNOWN, plan, similarity
from product import PRODUCT, QUESTIONS, gather, gap, draft, tickets, usable

ROLES = {"Alex": "requester", "Mira": "stakeholder", "Sam": "stakeholder", "Dev": "engineer"}
OWNERS = {"Review fix": "engineer", "Escalated": "engineer", "In delivery": "engineer",
          "Approval needed": "stakeholder", "Conflict": "stakeholder", "Closed": "nobody"}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def event(c, who, kind, text):
    c["events"].append(dict(at=now(), actor=who, kind=kind, text=text))


def move(c, status, text, pending=None):
    c.update(status=status, pending=pending, owner=OWNERS.get(status, "requester"),
             due=time.time()+float(os.getenv("RELAY_REMIND_SECONDS", "86400")))
    event(c, "Relay", "next", text)


def create(number, who, text):
    return dict(id=number, requester=who, title=text.splitlines()[0][:140], status="Intake",
                label=UNKNOWN, reason="", events=[], facts={}, pending=None, tickets=[],
                prd=None, versions=[], review=None, stats=[], route="", related=[], proposed=None,
                feedback=[], approved=None, revision=0, conflict=None, due=0, owner="requester")


def retrieve(c, prior):
    ranked = sorted(((similarity(c["title"], p["title"]), p) for p in prior if p["id"] != c["id"]),
                    key=lambda pair: pair[0], reverse=True)
    return [dict(id=p["id"], title=p["title"], status=p["status"], label=p["label"],
                 match=round(score, 2), resolution=p.get("resolution", ""),
                 scope=(p.get("prd") or {}).get("Proposed scope", ""),
                 region=p["facts"].get("region"))
            for score, p in ranked if score >= .32][:3]


def clarify(c, key, question=None):
    prompt = question or QUESTIONS[key]
    if key == "problem" and "productivity" in c["title"].lower():
        prompt = "Before choosing AI, which part of the agent’s day costs time and what impact does that have?"
    if key == "metric" and "users" in c["facts"]:
        prompt = "How will you measure improvement for this group? Give a numeric target and time window."
    move(c, "Needs context", prompt, key)


def classify(c, label, reason):
    old = c["label"]
    c.update(label=label, reason=reason)
    if old != label or not any(e["kind"] == "decision" for e in c["events"]):
        event(c, "Relay", "decision", f"{old} → {label}. {reason}")


def escalation(c, text):
    c["tickets"] = [dict(task="Investigate case #" + str(c["id"]), details=text,
                         acceptance=["Reproduce and verify the original report with the requester."],
                         status="Open", depends=[])]
    move(c, "Escalated", text)


def investigate_case(c, root):
    f = c["facts"]
    if "region" not in f:
        return clarify(c, "region")
    region = f["region"]
    if c["route"] == "dialer":
        if "hour" not in f:
            return clarify(c, "hour")
        hour = f["hour"]
        evidence = service.dial(region, hour)
        c["dialer"] = evidence
        if evidence.get("conflict"):
            classify(c, UNKNOWN, "No unique current calling policy.")
            return escalation(c, "Obtain a single authoritative policy from operations. No change permitted.")
        rule = evidence["policy"]
        event(c, "Relay", "tool", f"{evidence['log']}. Config ends {evidence['configured_end']}:00. "
              f"{rule['version']} permits {rule['start']:02}:00–{rule['end']:02}:00 exclusive of the end. "
              f"Retired versions ignored: {', '.join(evidence['ignored'])}.")
        if not rule["start"] <= hour < rule["end"] and not evidence["allowed"]:
            finding = f"Intentional restriction under sandbox {rule['version']}. No code or policy change."
        elif not rule["start"] <= hour < rule["end"]:
            classify(c, OPS, "Configuration permits calls outside policy.")
            return escalation(c, "Configuration is too permissive. Request an authorized review.")
        elif not evidence["allowed"]:
            finding = "Branch configuration stops calls before the policy cutoff. Ask operations to review."
            classify(c, OPS, finding)
            return escalation(c, finding)
        else:
            classify(c, BUG, "Policy and simulation allow this call. Report remains unexplained.")
            return escalation(c, "Obtain a failed call ID and trace. Do not loosen the policy.")
        classify(c, OPS, finding)
        return move(c, "Validate", finding + " Does this explain your report?")
    data = service.dashboard(region)
    event(c, "Relay", "tool", f"GET /sandbox/collections/{region} → {data['total']} vs "
          f"ledger {data['ledger']}. {data['log']}. Read SQL and replayed the fixture.")
    for key, value in (("expected", data["ledger"]), ("actual", data["total"])):
        reported = re.findall(r"\b\d+\b", f.get(key, ""))
        if reported and str(value) not in reported:
            return escalation(c, f"Reported {key} conflicts with the sandbox sample. Verify the dataset.")
    try:
        review = c["review"] = investigate.investigate(root, region)
    except (OSError, subprocess.SubprocessError) as exc:
        return escalation(c, f"Investigation interrupted ({type(exc).__name__}). Check Git and retry.")
    for attempt in review["attempts"]:
        event(c, "Relay", "test", attempt["hypothesis"] + (" · passed" if attempt["pass"] else " · failed"))
    if review["ready"]:
        return move(c, "Review fix", review["finding"] + " Local pull request ready for Dev.")
    escalation(c, review["finding"])


def next_step(c, root, advice=None):
    advice = advice or {}
    question = advice.get("question", "")
    proposed = advice.get("missing")
    if c["route"] in ("collections", "dialer"):
        return investigate_case(c, root)
    # A contextual question may reorder discovery, never bypass the evidence gate.
    eligible = PRODUCT if c["label"] in (NEW, ENH) else ("context", "expected", "actual")
    if (proposed in eligible and proposed not in c["facts"] and question.endswith("?")
            and not any(e["text"] == question for e in c["events"])):
        return clarify(c, proposed, question)
    if c["label"] in (NEW, ENH):
        missing = gap(c["facts"], PRODUCT)
        if missing:
            return clarify(c, missing)
        c["prd"] = draft(c)
        c["versions"].append({"prd": c["prd"], "at": now(), "approved": None})
        return move(c, "Approval needed", f"PRD v{len(c['versions'])} is ready. Ask Mira or Sam to review.")
    if c["label"] in (BUG, OPS):
        missing = gap(c["facts"], ("context", "expected", "actual"))
        if missing:
            return clarify(c, missing)
        return escalation(c, "No authorized integration covers this report. Reproduce from the recorded facts.")
    clarify(c, "intent", question or "What is the affected workflow? Describe a failure or the change you want.")


def intake(c, who, text, prior, root, use_model=False):
    start = time.perf_counter()
    event(c, who, "message", text)
    history = [e["text"] for e in c["events"] if e["kind"] == "message"]
    c["related"] = retrieve(c, prior)
    corrections = [(p["correction"], p["title"]) for p in prior if p.get("correction")]
    proposal = plan(history, c["facts"], c["related"], corrections, use_model)
    if proposal.get("warning"):
        event(c, "Relay", "warning", proposal["warning"])
    if c["pending"] == "intent" and proposal["label"] == UNKNOWN:
        proposal = plan([text], c["facts"], [], corrections, False)
    if len(history) == 1 or c["pending"] == "intent":
        classify(c, proposal["label"], proposal["reason"])
        c["route"] = proposal["tool"]
    if proposal["tool"] in ("collections", "dialer") and not c.get("correction"):
        c["route"] = proposal["tool"]
        classify(c, BUG, "Reported behavior differs from expectations. Check the sandbox before assigning blame.")
    refined = gather(c, text, proposal["facts"], c["pending"])
    if refined:
        event(c, "Relay", "evidence", "Requester clarified " + ", ".join(refined) + ".")
    if c["related"] and len(history) == 1:
        match = c["related"][0]
        if match["match"] >= .85 and match["status"] != "Closed":
            c["proposed"] = match["id"]
            event(c, "Relay", "memory", f"Possible duplicate of #{match['id']}. Confirm before linking.")
        elif match["resolution"]:
            event(c, "Relay", "memory", f"Prior case #{match['id']}: {match['resolution']}. Recheck current facts.")
    next_step(c, root, proposal)
    c["stats"].append(dict(engine=proposal["engine"], tokens=proposal["tokens"],
                           ms=round((time.perf_counter()-start)*1000)))


def rebuild_unapproved(c):
    """Replay requester evidence locally. Never mutate an agreed or disputed document."""
    if (c["status"] != "Approval needed" or c["approved"] or c["conflict"] or c["tickets"]
            or c["label"] not in (NEW, ENH) or len(c["versions"]) != 1
            or c["versions"][0]["approved"] or any(e["kind"] in ("amend", "retain", "accept")
                                                  for e in c["events"])):
        raise ValueError("Only an untouched, unapproved first draft can be rebuilt.")
    replay = {"facts": {}}
    for e in c["events"]:
        if e["actor"] == c["requester"] and e["kind"] == "message":
            gather(replay, e["text"], {}, None)
    if gap(replay["facts"], PRODUCT):
        raise ValueError("Recorded messages alone cannot support a complete draft.")
    changed = [k for k in PRODUCT if c["facts"].get(k) != replay["facts"][k]]
    if not changed:
        raise ValueError("No evidence changes.")
    c["facts"].update({k: replay["facts"][k] for k in PRODUCT})
    c["fact_sources"] = replay["fact_sources"]
    event(c, "Relay", "evidence", "Rebuilt from the original requester messages locally. "
          "Preserved v1 and corrected " + ", ".join(changed) + ".")
    next_step(c, None)


def permissions(c, who):
    role, state = ROLES[who], c["status"]
    allowed = ["note"]
    if state == "Closed":
        return ["reopen"] if who == c["requester"] or role == "engineer" else []
    if who == c["requester"]:
        if state == "Needs context":
            allowed.append("reply")
        if state == "Validate":
            allowed += ["confirm", "reopen"]
        if c["proposed"] and state == "Needs context":
            allowed += ["link", "distinct"]
    if role == "stakeholder":
        if state == "Approval needed":
            allowed.append("approve")
        if state in ("Approval needed", "In delivery", "Needs context") and c["label"] in (ENH, NEW):
            allowed.append("amend")
        if state == "Conflict" and who != c["conflict"]["by"]:
            allowed += ["accept", "retain"]
    if role == "engineer":
        if state in ("Needs context", "Escalated", "Approval needed", "Review fix"):
            allowed.append("correct")
        if state == "Review fix":
            allowed += ["merge", "reject"]
        if state in ("Escalated", "In delivery"):
            allowed += ["complete", "block"]
            if state == "Escalated" and c["route"] in ("collections", "dialer"):
                allowed.append("retry")
    return allowed


def apply(c, who, action, text, field, prior, root, use_model=False):
    if action not in permissions(c, who):
        raise PermissionError("Action unavailable for this identity or case state.")
    if action in ("note", "reply", "amend", "reject", "complete", "block", "correct",
                  "reopen", "accept", "retain", "confirm") and not text:
        raise ValueError("Add the requested evidence or rationale.")
    if action == "reply":
        return intake(c, who, text, prior, root, use_model)
    event(c, who, action, text or action.capitalize())
    if action == "note":
        c["feedback"].append({"by": who, "note": text})
    elif action == "correct":
        if field not in (BUG, NEW, ENH, OPS):
            raise ValueError("Choose a valid classification.")
        c.update(correction=field, route="product" if field in (ENH, NEW) else "clarify",
                 review=None, prd=None, tickets=[], approved=None)
        classify(c, field, "Engineer correction: " + text)
        next_step(c, root)
    elif action == "link":
        target = next(p for p in prior if p["id"] == c["proposed"])
        if target["status"] == "Closed" or target["label"] == DUP:
            raise ValueError("Related case changed. Continue separately.")
        classify(c, DUP, f"Requester confirmed the same issue as #{target['id']}.")
        c["parent"] = target["id"]
        move(c, "Watching", "Tracking original case for delivery.")
        c["owner"] = "Relay"
    elif action == "distinct":
        c["proposed"] = None
    elif action == "approve":
        c["approved"] = who
        c["versions"][-1]["approved"] = who
        c["tickets"] = tickets(c)
        move(c, "In delivery", "Approved. Engineering can start ticket 1. Measurement depends on it.")
    elif action == "amend":
        if field not in PRODUCT or field not in c["facts"] or not usable(field, text):
            raise ValueError("Choose a recorded field and a specific value. A metric requires a number.")
        c["conflict"] = dict(by=who, field=field, old=c["facts"][field], new=text, previous=c["status"],
                             pending=c["pending"])
        move(c, "Conflict", f"Proposed change to {field}. Delivery paused for independent review.")
    elif action in ("accept", "retain"):
        change = c["conflict"]
        c["conflict"] = None
        if action == "accept":
            c["facts"][change["field"]] = change["new"]
            c.setdefault("fact_sources", {})[change["field"]] = "stakeholder"
            c["approved"] = None
            if c["tickets"]:
                c["versions"][-1]["superseded_tickets"] = c["tickets"]
            c["tickets"] = []
            next_step(c, root)
        else:
            move(c, change["previous"], "Existing agreement retained.", change["pending"])
    elif action == "merge":
        try:
            run = investigate.merge(root, c["review"])
        except (ValueError, OSError, subprocess.SubprocessError):
            return escalation(c, "Merge verification failed. Inspect checkout and retry.")
        c["review"]["validation"] = run
        if run["pass"]:
            move(c, "Validate", "Sandbox main passed a fresh test run. Confirm the original discrepancy is resolved.")
        else:
            escalation(c, "Post-merge tests failed. Sandbox quarantined.")
    elif action == "retry":
        if c["review"]:
            c.setdefault("previous_reviews", []).append(c["review"])
        c.update(review=None, tickets=[])
        next_step(c, root)
    elif action == "reject":
        escalation(c, "Reviewer rejected the patch. " + text)
    elif action in ("block", "complete"):
        active = next(t for t in c["tickets"] if t["status"] != "Done")
        active.update(status="Blocked" if action == "block" else "Done", evidence=text)
        if action == "block":
            return move(c, c["status"], "Blocker reported. Dev to follow up: " + text)
        remaining = [t for t in c["tickets"] if t["status"] != "Done"]
        if remaining:
            remaining[0]["status"] = "Open"
            move(c, c["status"], "Dependency cleared. Next ticket ready for Dev.")
        else:
            move(c, "Validate", "Engineering supplied delivery evidence. Check it against the original request.")
    elif action == "confirm":
        c["resolution"] = text
        move(c, "Closed", "Requester verified the outcome. Saved for future comparisons.")
    elif action == "reopen":
        c.pop("resolution", None)
        c.pop("parent", None)
        escalation(c, "Validation failed or problem recurred. Investigate: " + text)
