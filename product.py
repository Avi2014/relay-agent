"""Extract evidence, request missing information and version product agreements."""
import re
from planner import FIELDS

PRODUCT = ("users", "problem", "metric", "scope", "dependency")
QUESTIONS = {
    "problem": "What task slows people down today, and what business impact does that have?",
    "users": "Who encounters this problem, and at what point in their work?",
    "metric": "What measurable result would count as success? Include a target and time window.",
    "scope": "What should the first version do? Could a simpler change solve this without AI?",
    "dependency": "Which current tools, permissions or integrations must this work with?",
    "context": "Which screen or endpoint, environment and time window were affected?",
    "expected": "What should happen for that example, and what is your reference?",
    "actual": "What happened instead? Include a reproducible example or error.",
    "region": "Which sandbox branch is affected, North or South? I’ll compare its records.",
    "hour": "At what local time did the attempted call fail? Include AM or PM.",
}


def labeled(line):
    """Only the requester can explicitly label a fact, regardless of model availability."""
    result = {}
    for part in re.split(r"[;\n]", line):
        key, sep, value = part.partition(":")
        name = key.strip().lower()
        if sep and name in FIELDS and value.strip():
            result[name] = value.strip()
    return result


def usable(name, value):
    """A quoted word can be genuine and still be insufficient for a PRD."""
    text = value.strip().lower().rstrip(".!?")
    if text in ("", "unknown", "unsure", "not sure", "skip", "tbd"):
        return False
    if name == "metric":
        return bool(re.search(r"\d", text))
    if name == "scope":
        return len(text.split()) >= 2 and text not in ("artificial intelligence", "use ai", "add ai")
    if name == "problem":
        return not re.match(r"^(?:we (?:need|want) .*?to )?(?:improve|increase|boost) .*productivity$", text)
    if name == "dependency":
        return not re.match(r"^(?:this|that|it|which) (?:delays?|reduces?|slows?|causes?)\b", text)
    return True


def extract(line, suggested, pending):
    """Parse independently of provider guesses and prefer complete requester statements."""
    explicit = labeled(line)
    result = {}
    places = set(re.findall(r"\b(north|south)\b", line.lower()))
    if len(places) == 1:
        result["region"] = places.pop()
    hour = re.search(r"\b(1[0-2]|[1-9])(?::[0-5]\d)?\s*([ap])\.?m\b", line.lower())
    if hour:
        result["hour"] = int(hour[1]) % 12 + (12 if hour[2] == "p" else 0)
    elif match := re.search(r"\b([01]?\d|2[0-3]):[0-5]\d\b", line):
        result["hour"] = int(match[1])
    # Keep labeled lines out of heuristic matching. An unrelated quote must not
    # prevent the local parser from identifying a fuller description.
    prose = "\n".join(part for part in re.split(r"[;\n]", line) if not labeled(part)).strip()
    if prose:
        for sentence in re.split(r"(?<=[.!?])\s+|\n", prose):
            for name, pattern in {
                "users": r"\b(?:agents|managers|supervisors|analysts|collectors|operators|reps|staff)\b",
                "problem": r"\b(?:waste|spend|delays?|manual|slows?|retyping|struggle|bottleneck|losing|takes)\b",
                "metric": r"\b(?:reduce|cut|target|reach|increase|under|decrease|from)\b.*\d",
                "dependency": r"\b(?:requires?|depends? on|integrate with|must use|connect to)\b",
                "scope": r"\b(?:first version|v1|pilot should|must support|should allow)\b",
                "expected": r"\b(?:expected|should show|should be)\b",
                "actual": r"\b(?:actual|instead|error code|returns)\b",
            }.items():
                if re.search(pattern, sentence, re.I):
                    value = sentence
                    if name == "users":
                        subject = re.match(r"(.+?\b(?:agents|managers|supervisors|analysts|collectors|operators|reps|staff))\s+(?:spend|waste|need|are|have|struggle)\b", sentence, re.I)
                        if subject:
                            value = subject[1]
                    if name == "problem" and name in result and re.match(r"^(this|that|it) ", sentence, re.I):
                        result[name] += " " + sentence
                    else:
                        result.setdefault(name, value)
    for name, value in suggested.items():
        if name in FIELDS and value in prose and value.lower() not in ("agent", "user", "team"):
            result.setdefault(name, value)
    result.update(explicit)
    if (pending in FIELDS and not result and len(line) >= 5 and not line.endswith("?")
            and not re.search(r"^(?:unknown|unsure|not sure|no idea|i don.t know|skip)\b", line, re.I)):
        result[pending] = line
    return {k: v for k, v in result.items() if k not in PRODUCT or usable(k, v)}


def gather(case, line, suggested, pending):
    """Refine inferred fields during discovery. Explicit values and decisions are protected."""
    incoming = extract(line, suggested, pending)
    explicit = labeled(line)
    sources = case.setdefault("fact_sources", {})
    changed = []
    for name, value in incoming.items():
        previous = case["facts"].get(name)
        source = "requester" if name in explicit else "inferred"
        if previous is not None and previous != value:
            if (name not in PRODUCT or source != "requester" or
                    sources.get(name) in ("requester", "stakeholder")):
                continue
            changed.append(name)
        case["facts"][name] = value
        if sources.get(name) not in ("requester", "stakeholder"):
            sources[name] = source
    return changed


def gap(facts, keys):
    # Select the highest-impact missing fact for this specific case.
    weights = {"problem": 6, "users": 5, "metric": 4, "scope": 3, "dependency": 2}
    if "users" in facts and "metric" in facts:
        weights["scope"] += 2
    if "scope" in facts:
        weights["dependency"] += 3
    return max((k for k in keys if k not in facts or (k in PRODUCT and not usable(k, facts[k]))),
               key=lambda k: weights.get(k, 1), default=None)


def draft(case):
    f = case["facts"]
    cohort = f["users"]
    scope, dependency = f["scope"], f["dependency"]
    criteria = [
        f"Verify the workflow for {cohort}. {scope}",
        "When a dependency is unavailable, show a recoverable error and retain entered work.",
        "Verify the pilot against the agreed target: " + f["metric"],
    ]
    alternatives = ("Compare a manual process change or a template with the proposed pilot "
                    "using the same cohort and metric.")
    edges = ["Missing input or permission", "Repeated submission", "Dependency timeout"]
    if (re.search(r"\b(?:summary|summaries)\b", scope, re.I)
            and re.search(r"\bedit\w*", scope, re.I) and re.search(r"\bapprov\w*", scope, re.I)
            and re.search(r"\btranscripts?\b", dependency, re.I) and "consent" in dependency.lower()
            and "read-only" in dependency.lower()):
        criteria[:2] = [
            "With customer consent and read-only transcript access, generate an editable summary. "
            "Prevent saving until the agent reviews and approves the text. Keep the transcript unchanged.",
            "Without consent or access, do not generate a summary. Explain why and allow manual notes.",
        ]
        alternatives = ("Compare the draft summary with a structured manual notes template. "
                        "Measure median documentation time for the same group with each workflow.")
        edges = ["Missing or withdrawn consent", "Unavailable transcript", "Agent rejects the draft",
                 "Repeated save after approval"]
    return {
        "Request": case["title"], "Affected users": cohort, "Problem and impact": f["problem"],
        "Proposed scope": f["scope"], "Existing capabilities and dependencies": f["dependency"],
        "Success metric": f["metric"],
        "Alternatives to compare": alternatives,
        "Acceptance criteria": criteria,
        "Edge cases": edges,
        "Open decisions": "Stakeholder to confirm the scope, fallback and measurement plan before handoff.",
    }


def tickets(case):
    f = case["facts"]
    return [
        {"task": "Implement pilot", "details": f["scope"], "depends": [],
         "acceptance": case["prd"]["Acceptance criteria"][:2], "status": "Open"},
        {"task": "Measure outcome", "details": f["metric"], "depends": [1],
         "acceptance": case["prd"]["Acceptance criteria"][2:], "status": "Blocked"},
    ]
