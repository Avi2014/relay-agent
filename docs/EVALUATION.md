# Evaluation and limitations

## 1. What was measured

**Rationale.** Classification and workflow correctness answer different questions. An intent label can be wrong even when the downstream policy safely recovers. A safe escalation can be the correct outcome.

**Offline results.** These are local Windows and Linux container results with no provider key. See [Windows tests](../evaluation/tests.txt), [container tests](../evaluation/docker.txt) and [all labeled predictions](../evaluation/offline.json).

| Check | Observation | Interpretation |
| --- | --- | --- |
| Workflow and integration tests | 23 passed, 0 failed in 7.523 s | Covers all five required scenarios and additional safeguards |
| Docker on Ubuntu WSL 2 | Same 23 tests passed in 5.290 s | Python 3.13.18, Git 2.47.3. The non-root application also passed an HTTP repair and restart check |
| Offline intent probes | 20/20 after revision, 17/20 initially | The original set was used to guide improvements. See the [saved baseline](../evaluation/baseline.json) |
| Additional probes | 24/25 correct, 96% | [Separate author-written set](../evaluation/challenge-results.json), frozen before revising the classifier |
| Median offline planner latency | 0.475 ms median and 0.56 ms p95 | Original 20 probes. Planner call only, excludes HTTP, SQLite persistence and Git |
| External inference | 0 reported tokens during offline probes | Offline mode issues no provider requests |
| Browser run | Five scenarios, 17 captioned captures, no observed page errors | Separate role keys, real local server, temporary store, desktop Chrome and a 390 px width check |

To reproduce the [browser checks](../tools/demo.cjs), run `node tools/demo.cjs` from the repository root with Node.js, Playwright and Chrome installed. The harness starts a separate local server on port 18876, uses a temporary store and writes browser captures under the ignored `.recording/` directory.

The fixed probe set is small and shares vocabulary with the examples. It provides a reproducible diagnostic and cannot establish production accuracy. Duplicate detection is evaluated separately because it depends on previous cases. A model score does not measure the quality of generated PRDs.

### Live classification benchmark

On 13 December 2026, Relay's planner with Gemini 3.1 Flash-Lite and local routing rules classified **16 of 20 reports correctly (80%)** across two runs. This measures the first classification for each synthetic report. It does not measure the model in isolation or whether a case reached a successful resolution.

The [first run](../evaluation/first-live.json) received 17 provider responses, of which 13 were correct (76.47%). Three requests returned HTTP 429. The local fallback classified all three correctly, giving the application 16/20. The log does not identify the specific rate limit.

The [combined report](../evaluation/combined-live.json) retains all 17 original provider responses, including errors. Only reports 17, 19 and 20 were retried. Each received the expected Unclear label. Coverage rose from 85% to 100% and application accuracy stayed at 80%. Run `python tools/verify_benchmark.py` to check the original file digest, retry history and scores without an API key.

| Expected category | First provider responses | Retried responses | Combined correct |
| --- | --- | --- | --- |
| Bug | 5/5 | — | 5/5 |
| New feature | 4/4 | — | 4/4 |
| Enhancement | 3/4 | — | 3/4 |
| Operations | 0/3 | — | 0/3 |
| Unclear | 1/1 | 3/3 | 4/4 |

The four errors all received the Unclear label. They concerned reducing queue time, resetting account settings, enabling team access and configuring an analyst role. The next experiment should test whether the planner can recognize an operations request while asking for missing execution details. For example, “Enable access for my team” should prompt a question about the resource and permissions before anyone grants access.

The first run recorded 5,951 tokens, a median planner latency of 1,106 ms and a p95 of 1,654 ms. Across the 20 successful provider responses, Relay recorded 6,986 tokens, a median of 1,255 ms and a p95 of 2,369 ms. These per-call measurements exclude time between retries. The slowest response took 7,215 ms.

## 2. Errors and recovery

**Rationale.** A useful evaluation preserves mistakes and checks the available recovery path.

The first three rows below are historical errors. Explicit action, failure and improvement patterns now resolve those cases. The last row shows a remaining error from the additional set.

| Report | Expected | Observed | Recovery |
| --- | --- | --- | --- |
| Nothing happens when I press save | Bug | Unclear | Ask what failed and obtain expected behavior |
| Could we have a calendar? | New feature | Unclear | Ask what capability is missing |
| Make the current dashboard faster | Enhancement | Bug | Dev can correct the label and record a reason |
| Let us sort the existing call log by agent | Enhancement | Bug | Ask Dev to correct the classification |

The remaining miss illustrates that lexical overlap with a call failure can outweigh improvement intent. Corrected examples are retrieved on future turns. The evaluation leaves the original example index unchanged.

A separate browser run exposed a false dialer route for post-call note taking. The rule was narrowed and a regression test added. A simulated wrong provider response also attempts to route a calling restriction into a product request and invent evidence. The policy preserves the local evidence check, rejects unsupported quotes and logs the disagreement.

### Live discovery regression

In the productivity walkthrough, two Gemini turns produced 280 and 379 reported tokens. The third received 473 tokens before response validation failed with a ValueError. The application completed that turn locally. The combined 1,132 tokens quantify provider usage, not the number of successful responses. The underlying response was not logged, so the precise validation error remains unknown.

The first draft kept an early technology suggestion as the scope and misread a business impact as a dependency. The defect was in the way the application retained initial guesses. It affected both live and local processing. The revised parser reads every supplied label independently, extracts complete problem statements alongside model quotes, and lets direct clarification replace inferred values during discovery. It preserves prior agreements. Replaying the requester messages locally produced a second unapproved version with the editable summary workflow, CRM consent dependency and measurable target. Two regression tests exercise the fallback path and revision safeguards. No live provider benchmark result is inferred from this session.

## 3. Test map

| Capability | Verification |
| --- | --- |
| Bug evidence and review | North 650 vs 500, baseline failure, small Git diff, unauthorized merge rejected, permitted merge verified, reopen |
| Product discovery | Unknown input, no guessed metric, full evidence in one reply, approval authorization, ticket dependencies and blockers |
| Reclassification | 19:00 policy cutoff, early South cutoff, 11:00 unexplained denial, multiple current policy records |
| Conflicting stakeholders | Original PRD preserved, proposer cannot accept, delivery suspended, revised draft requires approval |
| Failed resolution | Actual assertions 900 vs 600 and 300 vs 600, restored working tree, no merge |
| Memory and reliability | Linked case validation, restart, reminder, stale revision, audit consistency, corrected example retrieval |
| AI and transport | Timeout, malformed response, wrong route, non-repeating model question, missing API key for an authenticated HTTP request |

For a fresh comparison, run `python evaluate.py --live` with a free-tier project key. The live report computes provider-served accuracy separately, returns null when there are no valid responses, and exits with an error if any probe fell back locally. To retry only missing rows from a local run use `python tools/resume_live.py`.

## 4. Known limitations and unfinished work

- **Domain coverage.** Real investigations are limited to two synthetic services. Other issues gather context and escalate. The repair search is intentionally bounded. South requires payment-ID reconciliation. A North pass says nothing about South.
- **Language understanding.** The offline engine uses lexical retrieval and heuristics. It may accept an incomplete contextual answer, miss negation, lose details in multi-topic input or repeat a question when evidence remains insufficient. A numbered target is not automatically a valid business metric. PRD fallback and alternative suggestions require review.
- **Learning.** Prior cases and explicit corrections influence retrieval. Free-text feedback is stored without retraining. Existing documentation is represented by the sandbox policy and recorded PRDs. No general document ingestion, semantic search service, enterprise connector or model fine-tuning is included.
- **Authority and delivery.** The role chooser is for one trusted local evaluator. Local keys have no expiry. This is not a public multi-tenant deployment. There is no SSO, external ticket tracker, hosted GitHub pull request, email delivery, production rollout or automatic verification of manually entered business outcomes.
- **Reliability.** The SQLite writer is held during planner and Git calls. A crash can leave an orphaned sandbox directory because filesystem operations are outside the database transaction. The worker runs only while the server is active and catches up when restarted. The case list reads all snapshots. No load or retention testing was performed.
- **Verification boundary.** Docker was verified locally from the dedicated source ZIP using a temporary WSL engine. In a container with external networking disabled, the requester received HTTP 403 for a merge, the engineer merged a reviewed repair and the server returned saved validation evidence after restart. This tests a restart of the same container. Compose deployment and [AWS CodeBuild](AWS.md) remain unverified. Live classification required a second run to complete all 20 reports.

## 5. Next experiments

Use independently labeled paraphrases and multi-turn contradictions. Measure false merges, false duplicate links, unnecessary question count, escalation quality, time to verified closure, p95 latency and token consumption. Require zero unauthorized writes and zero merges with failing checks in the evaluation suite. For external use, introduce identity-scoped reads, a durable tool queue, protected execution workers and reviewed integration permissions first.
