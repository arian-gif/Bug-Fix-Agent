"""Run a repo's tests inside a locked-down Docker container."""

import re
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path

DOCKERFILE = Path(__file__).resolve().parent.parent / "sandbox" / "Dockerfile"
BUILD_TIMEOUT = 600
MAX_OUTPUT = 20_000

# pytest exit codes: 0 = all passed, 1 = some failed. Anything else means the
# tests did not run properly, which is not the same as finding a bug.
STATUS_BY_EXIT_CODE = {0: "passed", 1: "failed"}


class SandboxError(Exception):
    """The sandbox itself broke, so we learned nothing about the code."""


@dataclass
class TestResult:
    __test__ = False  # stops pytest from treating this class as a test

    status: str  # "passed", "failed", "error" or "timeout"
    exit_code: int | None
    output: str


def build_image(repo: Path) -> str:
    """Build an image holding the repo and its dependencies. Returns its tag."""
    tag = f"bugfix-sandbox:{uuid.uuid4().hex[:12]}"
    command = ["docker", "build", "-f", str(DOCKERFILE), "-t", tag, str(repo)]
    try:
        done = _run(command, BUILD_TIMEOUT)
    except FileNotFoundError:
        raise SandboxError("Docker is not installed on this machine.") from None
    except subprocess.TimeoutExpired:
        raise SandboxError("Building the image took too long.") from None
    if done.returncode != 0:
        raise SandboxError(f"Building the image failed:\n{_tail(done.stdout)}")
    return tag


def run_tests(
    image: str, test: str | None = None, timeout: int = 60, code: Path | None = None
) -> TestResult:
    """Run one test, or every test when `test` is None.

    `code` swaps in an edited copy of the repo, so a fix needs no new image.
    """
    if test is not None and test.startswith("-"):
        raise ValueError("A test name cannot start with '-'.")

    name = f"bugfix-{uuid.uuid4().hex[:12]}"
    try:
        done = _run(run_command(image, name, test, code), timeout)
    except FileNotFoundError:
        raise SandboxError("Docker is not installed on this machine.") from None
    except subprocess.TimeoutExpired as expired:
        # The timeout only stops the docker command. The container keeps going
        # until we remove it ourselves.
        _run(["docker", "rm", "-f", name], 30)
        return TestResult("timeout", None, _tail(expired.stdout))

    # Docker uses 125 when the container could not be started at all.
    if done.returncode == 125:
        raise SandboxError(f"The container did not start:\n{_tail(done.stdout)}")
    status = STATUS_BY_EXIT_CODE.get(done.returncode, "error")
    output = _tail(done.stdout)
    # Skipped tests, or code that quits early, also exit with 0. Neither is a pass.
    if status == "passed" and not re.search(r"\b\d+ passed\b", output):
        status = "error"
    return TestResult(status, done.returncode, output)


def run_command(image: str, name: str, test: str | None, code: Path | None) -> list[str]:
    mount = ["--mount", f"type=bind,source={code.resolve()},target=/work,readonly"] if code else []
    command = [
        "docker", "run", "--rm", "--name", name,
        "--network", "none",
        "--memory", "512m", "--memory-swap", "512m",
        "--cpus", "1",
        "--pids-limit", "128",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--read-only", "--tmpfs", "/tmp",
        *mount,
        image,
        "python", "-m", "pytest", "-p", "no:cacheprovider", "--tb=short",
    ]  # fmt: skip
    return command + ([test] if test else [])


def _run(command: list[str], timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout
    )


def _tail(output: bytes | None) -> str:
    """Keep the end of long output, since pytest prints its summary last."""
    return (output or b"").decode("utf-8", errors="replace")[-MAX_OUTPUT:]
