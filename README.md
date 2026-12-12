# Relay

A local product and engineering agent for the Autonomous AI Product & Engineering Agent assignment. Report an issue in plain English, inspect the evidence, and follow the work through review and requester validation.

**[Watch the captioned demo](docs/demo.mp4)** · [Run all five scenarios](docs/DEMO.md) · [Design and decisions](docs/DESIGN.md) · [Evaluation and limitations](docs/EVALUATION.md)

## Start locally

**Windows** · Double-click `start.cmd`. It opens a private role chooser and starts the server. Keep the terminal open. Select **Alex** to start, then open the other identities in separate tabs as needed. If the server is already running, open `.data/open.html` directly.

**Any platform** · Use Python 3.11 or newer with SQLite and Git on PATH. Tested with Python 3.13 on Windows. The application has no pip or npm runtime dependencies. Run these commands from the repository root.

```sh
git --version
python launch.py
```

Open the generated `.data/open.html` in a browser. Alternatively go to [the local app](http://127.0.0.1:18875/) and paste one role key from `.data/access.json`. Use the role button to sign out. Press Ctrl+C in the terminal to stop the server. Set `RELAY_PORT` before running `launch.py` to use another port. Set `RELAY_DATA` to a fresh directory for a clean run.

Only use synthetic data. Anyone who can read the private launch page or access file can act as any demo identity. Never include these files in a submission. The server does not serve the data directory.

| Identity | Role | Main actions |
| --- | --- | --- |
| Alex | Requester | Report, reply, link duplicates, validate and reopen |
| Mira and Sam | Stakeholders | Review a PRD, amend a field, resolve another stakeholder's proposed change |
| Dev | Engineer | Correct a decision, inspect and merge a sandbox change, report blockers and delivery evidence |

Switching tabs does not implicitly approve or refresh anything. Use **Refresh** when another role has acted. The interface signals incoming revisions and the API rejects stale writes.

## Container option

With Docker and the Compose plugin available, run the following from the root. Stop the native server first if using the same port.

```sh
docker compose up --build -d
docker compose exec relay cat /data/access.json
```

Use the local app link above with a printed key. The container publishes only on loopback and persists the database, credentials and sandboxes in a named volume. `docker compose down` stops it. The Docker files were reviewed but the image was not built on the development host because Docker was unavailable.

## AI modes

The default offline planner uses a small TF-IDF example index, context extraction, prior corrections and guarded tool selection. It does not call an external model. The five scenarios and all automated workflow tests run offline.

To use optional Gemini assistance, supply a **free-tier project** key in the server process environment and opt in. Use a non-billed project and check quotas before running. For PowerShell 7, in a fresh terminal from the repository root, run the following.

```powershell
$env:GEMINI_API_KEY = Read-Host 'Gemini key' -MaskInput
$env:RELAY_AI = 'gemini'
python launch.py
```

`RELAY_MODEL` defaults to `gemini-2.5-flash-lite`. Override it with an available compatible model if needed. The server sends up to eight recent case messages, known facts and related case summaries to Google's [generateContent API](https://ai.google.dev/api/generate-content). Review [Google's pricing and data-use table](https://ai.google.dev/gemini-api/docs/pricing) before enabling. The free tier can use submitted content for product improvement. Availability, quotas and account billing are external to Relay.

With no key the app stays local. A timeout, unsupported label or malformed response records a warning and falls back to the local planner. Check **Trace** for the actual last-turn engine. The integration was tested with simulated responses and failures. No live key was available for a provider run.

## Verification

```sh
python -m unittest discover -v
python evaluate.py
```

The first command exercises the actual Git and SQLite workflows in temporary directories. The second writes a labeled classification report to `evaluation/offline.json`. An optional `python evaluate.py --live` sends 20 synthetic reports using the environment key and writes a separate `evaluation/live.json`. Read the per-row engine and fallback fields before interpreting any live result.

## Submission contents

| PDF deliverable | Location |
| --- | --- |
| Deployable app and setup | `server.py`, `web/`, `launch.py`, `Dockerfile`, `compose.yaml` and this README |
| Source with commit history | Local Git repository. Inspect with `git log --oneline --reverse` |
| Architecture, design and decision log | [DESIGN.md](docs/DESIGN.md) |
| Investigation sandbox | `sandbox/` and `investigate.py` |
| Evaluation harness, cases and results | `tests/`, `evaluate.py`, [workflow output](evaluation/tests.txt), [probe results](evaluation/offline.json) |
| Short demonstration | [Captioned MP4](docs/demo.mp4), [rehearsal guide](docs/DEMO.md) and `tools/demo.cjs` |
| Limitations and unresolved problems | [EVALUATION.md](docs/EVALUATION.md) |

All pull requests, tickets, reviews and reminders stay in this local demonstration. Git branches and test executions are real. No GitHub account, production service or external messaging channel is connected.
