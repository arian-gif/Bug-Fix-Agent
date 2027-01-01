# Bug-fix agent

Takes a bug in a Python repo, proves it is real, writes a fix, tests it, and waits
for a human before opening a pull request. See `docs/agent-diagram.html` for the plan.

**Built so far:** the sandbox and the Reproduce step. There is no AI in it yet.

| Path | What it is |
|---|---|
| `practice/` | A tiny shop project with one bug left in on purpose |
| `sandbox/Dockerfile` | Recipe for the container that runs a repo's tests |
| `bugfix/sandbox.py` | Builds the container, runs tests with limits, reports the result |
| `bugfix/reproduce.py` | The Reproduce step: does this test really fail? |
| `tests/` | Tests for our own code |
| `.github/workflows/sandbox.yml` | Runs everything on GitHub, where Docker is available |

## Try it (PowerShell)

Set up once:

    python -m venv .venv
    .venv\Scripts\python -m pip install "pytest>=8"

See the practice bug. One test should fail:

    .venv\Scripts\python -m pytest practice

Test our own code. The Docker checks are skipped if Docker is not installed:

    .venv\Scripts\python -m pytest

With Docker, reproduce the bug in the sandbox:

    python -m bugfix.reproduce practice tests/test_cart.py::test_total_with_large_price
