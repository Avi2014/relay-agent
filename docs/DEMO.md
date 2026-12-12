# Rehearsal guide

Start the app as described in the [README](../README.md). Select Alex from the private role page. Keep one tab for each role. Use **New case** to pick a sample or type any report. The samples only populate the text field. They do not select a resolution. All service data, organizational policies, user responses and numerical targets below are fictional sandbox inputs.

## 1. Ambiguous bug

**Approach.** A branch is necessary because the same symptom has different underlying records. The settlement ledger is the independent expected value. A reproducible difference justifies a sandbox repair trial.

**Run.** As Alex, submit “The collection dashboard is showing incorrect numbers.” Reply “North”. Inspect **Evidence**, expand the data and the test results. Switch to Dev, refresh, select the case and inspect the diff. Choose **Merge in sandbox**. Return to Alex and refresh. Inspect the post-merge output before choosing **Verify & close**. Give the observed result as evidence. Try **Reopen case** if the problem recurs.

**Result.** The unfiltered total is 650. The ledger is 500. Pending 100 and void 50 account for the difference. The repair includes only posted rows. The branch and empty-data checks pass before review and again after merge. A new case still begins from the original defective sample, so another evaluator can reproduce the bug.

## 2. Ambiguous product requirement

**Approach.** AI is a proposed means. Establish the cost of the current workflow, users and an outcome before agreeing on the intervention.

**Run.** As Alex, submit “We need AI to improve agent productivity.” Reply “Collections agents spend five minutes typing notes after every call. This delays the next call.” Inspect the remembered facts. Supply the remaining evidence in a single reply or answer one gap at a time.

```text
Scope: Suggest editable summaries with agent review
Metric: Reduce median wrap time from 5 to 3 minutes in four weeks
Dependency: Read-only access to consented CRM transcripts
```

Read the PRD. As Mira, approve it only if the proposed scope, metric and fallback are acceptable. Dev can block or complete the implementation ticket and then supply outcome evidence on the measurement ticket. Alex can reject the delivered outcome by reopening.

**Result.** Both the target and proposed scope come from the requester. The PRD includes a simpler alternative and acceptance checks. Approval unlocks two dependent tickets. No actual improvement is claimed until evidence is supplied and the requester confirms it.

## 3. Incorrect initial classification

**Approach.** Compare the reported failure with the current business rule, configured window and actual dialer response. Retired guidance must not authorize a change.

**Run.** Submit “The system is not allowing agents to call customers after 7 PM. Please fix this.” Reply “North”. Inspect **Activity** and **Evidence**. Compare these additional reports in fresh cases.

| Report | Expected result |
| --- | --- |
| North calls blocked at 7 PM | Intentional restriction under synthetic OPS-7 v2 |
| South calls blocked at 6:30 PM | Branch configuration ends an hour too early. Escalate |
| North calls blocked at 11 AM | Simulation permits the call. Obtain a failed call ID |

**Result.** The original case changes from Bug to Operations. The 19:00 cutoff is a fictional rule, with no claim about real laws or regulations. No policy or configuration change occurs.

## 4. Conflicting stakeholder information

**Approach.** Keep approved wording and proposed changes separate. Block engineering work until a second stakeholder resolves the difference.

**Run.** Submit “We need an option to download reports.” Then send the following as Alex.

```text
Users: Branch supervisors
Problem: Hand-copying figures delays daily reconciliation
Scope: Download only masked CSV reports
Metric: Cut daily reporting from 30 to 10 minutes in one month
Dependency: Existing branch access rules
```

Mira approves. Sam opens **Propose change**, selects `scope` and enters “Export all columns without masking”. Inspect the before and after text. Sam cannot resolve this proposal. Mira selects **Keep agreement** and records why. Alternatively, **Accept revision** creates a new draft with the old PRD and ticket snapshot retained. Refresh each tab after writes.

**Result.** The original approval survives in version history. Keeping the agreement resumes work. Accepting a change requires another approval before new tickets are created. Free-form notes remain comments. Use an explicit proposal to change a decision.

## 5. Failed autonomous resolution

**Approach.** A plausible filter can still leave double-counting. Test candidate fixes against an independent expected total and cap attempts.

**Run.** As Alex submit “South collection totals are incorrect.” Inspect **Evidence** and open both test outputs. Then inspect **Tickets** as Dev.

**Result.** The dashboard shows 940. Filtering posted rows gives 900. Summing distinct amounts gives 300. Both disagree with 600 because one payment was replayed and two legitimate IDs share the same amount. Relay restores the source, withholds merge and asks engineering to reconcile by payment ID. The unresolved South case is intentional.

## Additional live checks

- Submit the same open report twice without a branch. Confirm the duplicate or keep it separate. Close the original and refresh the linked case to request independent validation.
- As Dev, correct a mistaken intent and enter supporting evidence. Submit the same report again to exercise retrieval of the correction.
- For a rapid reminder, set `RELAY_REMIND_SECONDS=30` before starting. Leave a case waiting and refresh after the next ten-second scheduler pass.
- To change the core workflow during discussion, adjust the relative weights in `product.gap`, restart and rerun the tests. To introduce a conflicting policy, use the fixture in `test_conflicting_policy_escalates`, which leaves permanent records unchanged.

## Reproduce the browser walkthrough

The optional browser test requires Node, Playwright and Chrome. Set `PLAYWRIGHT_PATH` to a local Playwright package directory if it is outside normal Node resolution. Run `node tools/demo.cjs`. The harness starts a private server on port 18876 with an isolated store, exercises the roles, checks a narrow viewport and writes captioned browser captures to an ignored session directory. It uses a caption overlay for recording only. With FFmpeg installed, run the following in the generated session directory.

```sh
ffmpeg -f concat -safe 0 -i frames.txt -vf "fps=12,format=yuv420p" -c:v libx264 -crf 16 -movflags +faststart demo.mp4
```

The delivered video is a silent, captioned sequence of browser captures from the working application. The user actions and resulting assertions are preserved in the harness.
