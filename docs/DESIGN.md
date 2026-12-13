# Architecture and decision log

## 1. System boundary

**Rationale.** Within a ten-hour delivery window, the riskiest claim to prove is that a report can progress from ambiguity to a verifiable outcome. A single local process keeps the evidence, access checks and recovery paths inspectable. The only external inference path is explicitly enabled by the operator.

**Implementation.** The browser calls a standard-library HTTP server. The server authenticates a local identity before accepting any case action. The case policy picks the next capability from the report, remembered facts, prior cases, permissions and tool outcomes. A periodic worker handles reminders and linked cases.

```mermaid
flowchart TD
    UI[Browser workspace] --> HTTP[server.py / authenticated API]
    HTTP --> Store[store.py / revision check]
    Store --> Agent[agent.py / case policy]
    Agent --> Plan[planner.py / local retrieval]
    Plan -. optional .-> LLM[Gemini / JSON suggestion]
    Agent --> Product[product.py / PRD and approval]
    Agent --> Tools[investigate.py / authorized tools]
    Tools --> Data[Sandbox SQLite / logs / dialer]
    Tools --> Git[Isolated Git checkout and tests]
    Store --> DB[(SQLite cases and audit)]
    Worker[Reminder worker] --> Store
```

## 2. Intelligent requirement gathering

**Rationale.** Two reports with the same title may have different evidence. Extracting multiple facts from a single answer avoids repeating questions. A metric or dependency that the reporter never supplied should remain missing.

**Implementation.** `planner.plan` ranks intent and optionally asks Gemini for quoted facts, an intent, a tool suggestion and a missing field. `product.extract` accepts supported labels, recognized natural-language evidence and contextual replies. Exact substring checks constrain model-supplied values. Numeric targets require a digit. The local planner rejects a few common non-answers. It does not guarantee that a given number is a meaningful target.

`agent.next_step` first checks tool-specific prerequisites. For example, a collections discrepancy needs a region, while a call needs a region and local hour. Contextual model questions can reorder eligible missing fields. Otherwise `product.gap` scores missing fields, with weights that change when scope or other facts are known. A report supplying everything at once can skip discovery. During discovery, a labeled requester clarification can refine an inferred value. It cannot replace stakeholder decisions. The application records which facts were refined. A draft can be rebuilt from original messages only before approval and before any amendment, with the original version retained. An amendment uses a separate review path.

## 3. Classification and revision

**Rationale.** A reported failure is a hypothesis. The dialer may be enforcing an intentional restriction. The system must also handle weak intent signals without claiming high confidence.

**Implementation.** Exact prior engineer corrections and explicit action or failure signals take precedence over topic similarity. The local classifier tokenizes examples, weights terms using inverse document frequency, then selects the example with highest cosine similarity. A score below 0.095 yields Unclear. Similarity is a ranking signal, with no probability interpretation. Engineer corrections enter subsequent retrieval. Gemini may suggest a classification on general reports. Recognized collection and dialer evidence checks retain precedence. No model output grants permissions.

Reports with title similarity of at least 0.32 are eligible as related knowledge. The three closest matches carry prior resolution and PRD scope. An open match of at least 0.85 prompts for duplicate confirmation during discovery. A confirmed link tracks the parent until closure and then requests validation. Matching alone cannot close a case. Domain checks can still override a learned label.

## 4. Autonomous bug resolution

**Rationale.** The expected result must come from an independent source. A successful command alone does not establish that a fix addresses the reported symptom.

**Implementation.** `sandbox/collections_app.py` exposes synthetic payment records, request logs, an independent settlement ledger and branch settings. The same service functions back the read-only API and the agent's in-process tools. Payment totals come from a real SQLite query. The service uses the original fixture on every new case.

1. Compare the report, current service result and expected ledger. A conflicting reported total escalates for reconciliation.
2. Copy the two trusted fixture modules to a unique directory, initialize Git, commit the baseline and create `fix/posted-totals`.
3. Run the appropriate regional test and an empty-data test in a separate interpreter. Inspect the source query. Try only reviewed SQL templates. No model text, user code or shell command is executed.
4. Stop at the first passing candidate. Record its Git commit, comparison with `main`, test evidence and local review request. If two attempts fail, restore the file and escalate with both outputs.
5. Require Dev to merge. Verify the branch head and clean working tree, fast-forward sandbox `main`, rerun checks, and ask Alex to validate. A failed verification prompts escalation.

North checks are deliberately scoped to North and empty input. South remains a known defect. The sandbox is a functional isolation boundary for this fixture, with no hostile-code containment guarantees. The base service is never deployed or replaced.

## 5. Product requirements and conflicts

**Rationale.** Implementation requires an agreed problem, affected users, scope, success metric and dependencies. Revising an approved decision should preserve its context, author and downstream commitments.

**Implementation.** A complete evidence set produces a versioned PRD with alternatives, acceptance criteria, edge cases and open decisions. Approval creates an implementation ticket followed by a blocked measurement ticket. A stakeholder amendment records old and new text, pauses delivery and requires a different stakeholder to decide. Retaining resumes the prior state. Accepting archives prior ticket state, revises the PRD when complete and clears approval. Free-form comments do not silently amend an agreed field.

## 6. Ownership and memory

**Rationale.** A ticket is an intermediate handoff. Delivery evidence and requester confirmation have distinct meanings, and an unresolved dependency needs an owner.

**Implementation.** The primary paths are shown below. Role-specific actions are computed on the server for every write.

| Current state | Owner | Exit |
| --- | --- | --- |
| Needs context | Requester | Reply, confirm duplicate or supply missing evidence |
| Review fix | Engineer | Merge, reject or correct diagnosis |
| Approval needed | Stakeholder | Approve or propose amendment |
| Conflict | Other stakeholder | Retain or revise |
| In delivery / Escalated | Engineer | Block, report evidence, retry eligible investigation or complete |
| Watching | Relay | Track parent changes, request validation when parent closes |
| Validate | Requester | Confirm or reopen |
| Closed | Requester or engineer | Reopen with a reason |

The worker runs every ten seconds and records overdue in-app reminders, defaulting to a 24-hour interval. A browser checks every 15 seconds for newer revisions without replacing unsent text. Closed resolutions, historical scopes and engineer corrections are retrieved on future cases. Human notes remain auditable evidence. For the synthetic calling rule, retired records are excluded and zero or multiple current versions trigger escalation.

## 7. Persistence, access and operations

**Rationale.** Concurrent reviewers can act on different versions of the same decision. Silent overwrites would defeat stakeholder review.

**Implementation.** A SQLite write transaction reads the current case and checks its revision before applying a command. An updated JSON snapshot and new audit rows commit together. The HTTP layer returns 401 for invalid keys, 403 for forbidden actions and 409 for stale revisions. The audit table is append-only by application convention. Filesystem administrators can alter it.

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Process health, no credentials required |
| `GET /api/cases` | Identity, visible cases and allowed actions |
| `POST /api/cases` | Create with `action` and `text`. Existing cases also require `id` and `revision`. Certain actions require `field` |
| `GET /sandbox/collections/north` | Original dashboard response, rows, ledger reference and synthetic log |
| `GET /sandbox/dialer/south/18` | Hourly simulation, configuration and policy evidence |

Authenticated requests use `Authorization: Bearer <local-role-key>`. All identities share one synthetic organization and can read its cases. The UI exports JSON including activity, version snapshots, tests, commits and turn statistics. Provider timeouts are bounded at 12 seconds. Git and interpreter calls have independent deadlines. No provider credentials are included in the browser payload.

## 8. Decision log

| Decision | Considered and rejected | Choice and cost |
| --- | --- | --- |
| Delivery target | Multiple deployed services require infrastructure and credentials | One local server with an optional container. Writes serialize during investigation |
| Inference | Provider-only inference would make an unconfigured demo unusable | Offline retrieval plus opt-in Gemini. Local understanding is limited and measurable |
| Tool safety | Letting a model emit arbitrary executable patches would require a hardened execution environment | Two trusted repair templates and explicit Git review. Coverage stays narrow |
| Evidence | A scripted success response cannot demonstrate a failed repair | Execute SQL, fail a baseline, run scoped checks and store both South failures |
| Git integration | Hosted pull requests require an external repository and publication authority | Real local commits with an application review record. No GitHub PR URL |
| Approval | Overwriting a document makes earlier commitments hard to reconstruct | Version proposed changes and require an independent resolver. Extra review step |
| Memory | Automatic retraining from every comment could absorb unverified advice | Retrieve prior work and explicit engineer corrections. Lexical matching can miss paraphrases |
| Discovery | A fixed series of form questions repeats supplied information | Extract multiple fields, rank remaining gaps and permit bounded model questions. Ambiguous prose can still need explicit labels |
| Regression found during testing | Treating every occurrence of “after” as a call restriction misrouted post-call work | Require a time or an actual restriction cue. Keep the discovered case as a regression test |
| Live discovery failure | First-write-wins memory protected vague initial guesses and discarded clearer requester evidence | Track the source of facts, prefer explicit labels during discovery and retain the original draft during recovery |
| Review readability | Default Windows newline conversion obscured the substantive patch | Preserve the checkout newline style and verify a compact SQL diff |
