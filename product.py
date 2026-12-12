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


def extract(line, suggested, pending):
    """Explicit labels beat heuristic guesses. Never replace established facts here."""
    result = dict(suggested)
    for part in re.split(r"[;\n]", line):
        key, sep, value = part.partition(":")
        if sep and key.lower().strip() in FIELDS and value.strip():
            result[key.lower().strip()] = value.strip()
    places = set(re.findall(r"\b(north|south)\b", line.lower()))
    if len(places) == 1:
        result["region"] = places.pop()
    hour = re.search(r"\b(1[0-2]|[1-9])(?::[0-5]\d)?\s*([ap])\.?m\b", line.lower())
    if hour:
        result["hour"] = int(hour[1]) % 12 + (12 if hour[2] == "p" else 0)
    elif match := re.search(r"\b([01]?\d|2[0-3]):[0-5]\d\b", line):
        result["hour"] = int(match[1])
    if not any(k in FIELDS for k in result):
        for sentence in re.split(r"(?<=[.!?])\s+|\n", line):
            for name, pattern in {
                "users": r"\b(?:agents|managers|supervisors|analysts|collectors|operators|reps|staff)\b",
                "problem": r"\b(?:waste|spend|delay|manual|slows?|retyping|struggle|bottleneck|losing|takes)\b",
                "metric": r"\b(?:reduce|cut|target|reach|increase|under|decrease|from)\b.*\d",
                "dependency": r"\b(?:requires?|depends? on|integrate with|must use|connect to)\b",
                "scope": r"\b(?:first version|v1|pilot should|must support|should allow)\b",
                "expected": r"\b(?:expected|should show|should be)\b",
                "actual": r"\b(?:actual|instead|error code|returns)\b",
            }.items():
                if re.search(pattern, sentence, re.I):
                    result.setdefault(name, sentence)
    if (pending in FIELDS and not result and len(line) >= 5 and not line.endswith("?")
            and not re.search(r"^(?:unknown|unsure|not sure|no idea|i don.t know|skip)\b", line, re.I)):
        result[pending] = line
    if "metric" in result and not re.search(r"\d", result["metric"]):
        result.pop("metric")
    return result


def gap(facts, keys):
    # Select the highest-impact missing fact for this specific case.
    weights = {"problem": 6, "users": 5, "metric": 4, "scope": 3, "dependency": 2}
    if "users" in facts and "metric" in facts:
        weights["scope"] += 2
    if "scope" in facts:
        weights["dependency"] += 3
    return max((k for k in keys if k not in facts), key=lambda k: weights.get(k, 1), default=None)


def draft(case):
    f = case["facts"]
    cohort = f["users"]
    subject = re.match(r"(.+?\b(?:agents|managers|supervisors|analysts|collectors|operators|reps|staff))\b", cohort, re.I)
    if subject:
        cohort = subject[1]
    return {
        "Request": case["title"], "Affected users": cohort, "Problem and impact": f["problem"],
        "Proposed scope": f["scope"], "Existing capabilities and dependencies": f["dependency"],
        "Success metric": f["metric"],
        "Alternatives to compare": "Try a manual process change or a template first. Compare both "
            "with the proposed pilot using the same cohort and metric.",
        "Acceptance criteria": [
            f"Verify the requested workflow with {cohort} using {f['dependency']}. Test this behavior: {f['scope']}",
            "When a dependency is unavailable, show a recoverable error and retain entered work.",
            "Verify the pilot against the agreed target: " + f["metric"],
        ],
        "Edge cases": ["Missing input or permission", "Repeated submission", "Dependency timeout"],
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
