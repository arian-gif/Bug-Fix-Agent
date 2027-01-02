"""The Verifier: decides whether a fix works. Plain code, so it cannot be talked round."""

import re
from dataclasses import dataclass
from pathlib import Path

from bugfix.sandbox import run_tests

FAILURE_LINE = re.compile(r"^(?:FAILED|ERROR) (.+?)(?: - .*)?$", re.MULTILINE)


@dataclass
class Verdict:
    passed: bool
    feedback: str


def failing_tests(output: str) -> set[str]:
    """Read test names from the summary pytest prints at the end."""
    return set(FAILURE_LINE.findall(output))


def verify(image: str, test: str, code: Path, already_failing: set[str]) -> Verdict:
    """The broken test must pass, and nothing that used to pass may fail."""
    target = run_tests(image, test, code=code)
    if target.status != "passed":
        return Verdict(False, f"The test still does not pass ({target.status}):\n{target.output}")

    everything = run_tests(image, code=code)
    if everything.status not in ("passed", "failed"):
        return Verdict(False, f"The full test run broke ({everything.status}):\n{everything.output}")
    newly_broken = failing_tests(everything.output) - already_failing
    if newly_broken:
        names = ", ".join(sorted(newly_broken))
        return Verdict(False, f"The fix broke other tests: {names}\n{everything.output}")
    return Verdict(True, "")
