# Relay walkthrough evidence

The four synthetic cases below cover the five mandatory scenarios. This summary was checked against the local case snapshots and their matching audit events on 13 December 2026. It excludes access keys and private workspace files.

| Scenario | Case | Observed result |
| --- | --- | --- |
| Ambiguous bug | 1 | North showed 650 against a 500 ledger. A posted-only filter passed the scoped checks. Dev merged in the sandbox and Alex confirmed the result. Closed. |
| Ambiguous product requirement | 2 | The first draft lost specific evidence. Local recovery preserved v1, and Mira approved v2 with editable summaries, agent approval and read-only access to consented transcripts. Reducing documentation time from five to three minutes in four weeks remains a target. |
| Incorrect classification | 3 | A blocked North call at 19:00 moved from Bug to Operations under the active synthetic rule OPS-7 v2. Alex confirmed the explanation. Closed without changing the rule. |
| Disagreement | 2 | Sam proposed automatic CRM saving. Mira retained the approved review step. No conflict remains. The implementation ticket is open and measurement is blocked pending delivery. |
| Failed repair | 4 | South showed 940 against 600. Filtering out a pending 40 left 900 because payment e appeared twice. Deduplicating amounts returned 300 because e and f were both worth 300. Both checks failed. The original file was restored, the branch had no new commits and an open ticket asks engineering to reconcile by payment ID. |

## Model and tool boundaries

Of eight recorded intake turns, six used Gemini 3.1 Flash-Lite as planner. One was local and one fell back to local processing during product discovery. The recorded total of 2,779 tokens includes 473 reported for the fallback turn. These counts describe usage. They do not measure classification accuracy. The application selected the authorized checks, ran the SQL and Git tools and enforced review permissions. Stakeholder decisions were manual.

The failure in South remains open intentionally. A successful demonstration means the system stopped after two failed attempts and handed the evidence to engineering. The pilot also remains open until delivery and measurement evidence exist.
