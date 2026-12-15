# Relay

A local product and engineering agent for the Autonomous AI Product & Engineering Agent assignment. Report an issue in plain English, inspect the evidence, and follow the work through review and requester validation.

**[Project summary (3:47)](docs/summary.mp4)** · [Download summary](https://raw.githubusercontent.com/Avi2014/relay-agent/main/docs/summary.mp4)

**[Full walkthrough (12:02)](docs/walkthrough.mp4)** · [Download walkthrough](https://raw.githubusercontent.com/Avi2014/relay-agent/main/docs/walkthrough.mp4)

The walkthrough covers collection totals, product discovery, calling hours, conflicting stakeholder requests and a failed repair.

[Short captioned demo](docs/demo.mp4) · [Design and decisions](docs/DESIGN.md) · [Evaluation and limitations](docs/EVALUATION.md)

## Start locally

**Windows** · Double-click `start.cmd`. It opens a private role chooser and starts the server. Keep the terminal open. Select **Alex** to start, then open the other identities in separate tabs as needed. If the server is already running, open `.data/open.html` directly.

**Any platform** · Use Python 3.11 or newer with SQLite and Git on PATH. Tested with Python 3.13 on Windows. The application has no pip or npm runtime dependencies. Run these commands from the repository root.

```sh
git --version
python launch.py
```

Open the generated `.data/open.html` in a browser. Alternatively go to [the local app](http://127.0.0.1:18875/) and paste one role key from `.data/access.json`. Use the role button to sign out. Press Ctrl+C in the terminal to stop the server. Set `RELAY_PORT` before running `launch.py` to use another port. For a clean run, set `RELAY_DATA` to a new directory outside the repository and run `python launch.py --open`.

Only use synthetic data. Anyone who can read the private launch page or access file can act as any demo identity. Never include these files in a submission. The server does not serve the data directory.

| Identity | Role | Main actions |
| --- | --- | --- |
| Alex | Requester | Report, reply, link duplicates, validate and reopen |
| Mira and Sam | Stakeholders | Review a PRD, amend a field, resolve another stakeholder's proposed change |
| Dev | Engineer | Correct a decision, inspect and merge a sandbox change, report blockers and delivery evidence |

Switching tabs does not implicitly approve or refresh anything. Use **Refresh** when another role has acted. The interface signals incoming revisions and the API rejects stale writes.

## Container option

With a local Docker daemon, run `python tools/check_container.py` for a container smoke test without publishing any ports. The optional [AWS CodeBuild guide](docs/AWS.md) explains how to generate its own source ZIP. Running and testing Relay locally requires no AWS account.

With Docker and the Compose plugin available, run the following from the root. Stop the native server first if using the same port.

```sh
docker compose up --build -d
docker compose exec relay cat /data/access.json
```

Use the local app link above with a printed key. Compose publishes only on loopback and persists the database, credentials and sandboxes in a named volume. `docker compose down` stops it.

**Verified locally on WSL 2.** The Docker image built from the 21-file source ZIP passed all 23 tests, plus a live HTTP check of role permissions, Git repair and persistence after restart. [View the Docker test output](evaluation/docker.txt). The temporary builder lacked a network bridge, so the trusted build used `python3 tools/check_container.py --build-network host` to download packages. The running container used no external network. Compose and hosted AWS builds were not exercised.

## AI modes

The default offline planner uses a small TF-IDF example index, context extraction, prior corrections and guarded tool selection. It does not call an external model. The five scenarios and all automated workflow tests run offline.

**Live verification** · Double-click `start-live.cmd` on Windows or run `python launch.py --live --open` in a private terminal. Enter a [Gemini key](https://ai.google.dev/gemini-api/docs/api-key) from an eligible free-tier project at the hidden prompt. The key stays in server memory. An existing `GEMINI_API_KEY` environment variable is also supported. The launcher sends one synthetic report and checks for a real provider response before it opens the role page. Stop an already running local server before launching another on the same port.

The default is `gemini-3.1-flash-lite`. [Google's availability notice](https://ai.google.dev/gemini-api/docs/deprecations) restricts the older 2.5 Flash-Lite to projects with prior usage. Choose a compatible model by setting `RELAY_MODEL`. The server sends up to eight recent case messages, known facts and related case summaries to Google's [generateContent API](https://ai.google.dev/api/generate-content). Review [Google's pricing and data-use table](https://ai.google.dev/gemini-api/docs/pricing) before enabling. The free tier can use submitted content for product improvement. Availability, quotas and account billing are external to Relay.

The standard launcher runs locally by default. The live launcher stops if verification fails. A timeout, unsupported label or malformed response records a warning and falls back to the local planner. Check **Trace** for the actual last-turn engine and token totals. The automated tests simulate provider responses.

**[Live benchmark](docs/EVALUATION.md#live-classification-benchmark)** · Relay classified **16 of 20** synthetic reports correctly with Gemini and its routing rules. The first run received 17 provider responses. Retrying the three rate-limited reports completed coverage. All four errors were classified as Unclear, including every Operations report in this set.

## Verification

See [the walkthrough results](evaluation/walkthrough.md) for the four saved cases covering all five scenarios. On Windows, double-click `evaluate-live.cmd` for the optional 20-report Gemini benchmark. The launcher asks before sending any reports and uses the private key prompt unless an environment key is already set.

If a local run has missing provider responses, check your available quota and run `resume-live.cmd` or `python tools/resume_live.py`. It skips all previously served rows, including mistakes, and stops at the first new fallback. It checkpoints a combined score in `evaluation/live-resumed.json` while preserving `evaluation/live.json`. Verify the saved [first run](evaluation/first-live.json) and [combined results](evaluation/combined-live.json) offline with `python tools/verify_benchmark.py`.

```sh
python -m unittest discover -v
python evaluate.py
python evaluate.py --challenge
```

The first command exercises the actual Git and SQLite workflows in temporary directories. The second writes a labeled classification report to `evaluation/offline.json`. The third runs a separate 25-case set. An optional `python evaluate.py --live` sends 20 synthetic reports using a private prompt or environment key and writes a separate `evaluation/live.json`. Read the per-row engine and fallback fields before interpreting any live result.

## Submission contents

| PDF deliverable | Location |
| --- | --- |
| Deployable app and setup | `server.py`, `web/`, `launch.py`, `Dockerfile`, `compose.yaml` and this README |
| Source with commit history | [GitHub commits](https://github.com/Avi2014/relay-agent/commits/main/) or `git log --oneline --reverse` in a clone |
| Architecture, design and decision log | [DESIGN.md](docs/DESIGN.md) |
| Investigation sandbox | `sandbox/` and `investigate.py` |
| Evaluation harness, cases and results | `tests/`, `evaluate.py`, [workflow output](evaluation/tests.txt), [probe results](evaluation/offline.json) |
| Demonstration videos | [Project summary](docs/summary.mp4), [full walkthrough](docs/walkthrough.mp4) and [short captioned demo](docs/demo.mp4) |
| Limitations and unresolved problems | [EVALUATION.md](docs/EVALUATION.md) |

All pull requests, tickets, reviews and reminders stay in this local demonstration. Git branches and test executions are real. No GitHub account, production service or external messaging channel is connected.
