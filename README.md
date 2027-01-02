# Bug-fix agent

Takes a bug in a Python repo, proves it is real, writes a fix, tests it, and waits
for a human before opening a pull request. See `docs/agent-diagram.html` for the plan.

**Built so far:** it reproduces a bug, finds the cause, writes a fix and tests it, with
up to 3 retries and a spending cap. It prints the fix; it does not open pull requests yet.

| Path | What it is |
|---|---|
| `practice/` | A tiny shop project with one bug left in on purpose |
| `bugfix/loop.py` | The main loop that runs every step in order. Start reading here |
| `bugfix/triage.py` | Triage Agent: finds the cause, cannot edit |
| `bugfix/patch.py` | Patch Agent: writes the smallest fix, cannot edit tests |
| `bugfix/verify.py` | Verifier: plain code that decides whether the fix works |
| `bugfix/ai.py` | Model, tool and budget setup shared by both agents |
| `bugfix/repo_tools.py` | Search, read and edit, with the safety limits |
| `bugfix/mcp_server.py` | Offers those tools over MCP |
| `bugfix/sandbox.py`, `sandbox/Dockerfile` | Runs tests in a locked-down container |
| `bugfix/reproduce.py` | The Reproduce step on its own |
| `tests/` | Tests for our own code. `scripted.py` is a fake Claude |
| `.github/workflows/` | Our tests, the Claude connection check, and a real agent run |

## Try it (PowerShell)

Set up once:

    python -m venv .venv
    .venv\Scripts\python -m pip install -e ".[agent,dev]"

See the practice bug. One test should fail:

    .venv\Scripts\python -m pytest practice

Test our own code. The Docker checks are skipped if Docker is not installed:

    .venv\Scripts\python -m pytest

With Docker and access to a model, run the agents:

    python -m bugfix.loop practice tests/test_cart.py::test_total_with_large_price
