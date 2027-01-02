"""The main loop: reproduce, triage, then patch and verify until it works.

Usage: python -m bugfix.loop practice tests/test_cart.py::test_total_with_large_price
"""

import argparse
import asyncio
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from agents.exceptions import MaxTurnsExceeded

from bugfix.ai import DEFAULT_MODEL, Budget, OverBudget
from bugfix.patch import write_fix
from bugfix.repo_tools import copy_repo, make_diff
from bugfix.sandbox import SandboxError, build_image, run_tests
from bugfix.triage import find_cause
from bugfix.verify import failing_tests, verify

MAX_RETRIES = 3
SHOWN_TO_AGENT = 6_000  # characters of test output


@dataclass
class Outcome:
    status: str  # "fixed", "not reproduced", "could not tell", "gave up" or "over budget"
    detail: str
    diff: str = ""
    attempts: int = 0


async def fix_bug(repo: Path, test: str, budget: Budget, model=None) -> Outcome:
    """Try to fix one failing test. The repo itself is never changed, only a copy."""
    image = build_image(repo)
    with tempfile.TemporaryDirectory() as folder:
        # The container runs as a different user, who must be able to read the copy.
        Path(folder).chmod(0o755)
        code = Path(folder) / "repo"
        copy_repo(repo, code)

        say("Reproduce")
        before = run_tests(image, test, code=code)
        if before.status == "passed":
            return Outcome("not reproduced", "The test passes, so there is nothing to fix.")
        if before.status != "failed":
            return Outcome("could not tell", before.output)
        everything = run_tests(image, code=code)
        if everything.status != "failed":
            return Outcome("could not tell", f"The full test run broke:\n{everything.output}")
        already_failing = failing_tests(everything.output)
        failure = shorten(before.output)

        attempt = 0
        try:
            say("Triage")
            cause = await find_cause(test, failure, code, budget, model)
            print(cause)

            last_attempt = ""
            for attempt in range(1, MAX_RETRIES + 2):
                say(f"Patch, attempt {attempt}")
                copy_repo(repo, code)  # undo the last attempt
                try:
                    summary = await write_fix(
                        test, failure, cause, last_attempt, code, budget, model
                    )
                except MaxTurnsExceeded:
                    last_attempt = "You ran out of steps. Use fewer tools before editing."
                    print(last_attempt)
                    continue
                diff = make_diff(repo, code)
                if not diff:
                    last_attempt = "You did not change any code."
                    print(last_attempt)
                    continue
                print(diff)

                say("Verify")
                verdict = verify(image, test, code, already_failing)
                if verdict.passed:
                    print("The test passes, and nothing else broke.")
                    return Outcome("fixed", summary, diff, attempt)
                feedback = shorten(verdict.feedback)
                print(feedback)
                last_attempt = f"{diff}\n\nResult:\n{feedback}"
        except OverBudget as problem:
            return Outcome("over budget", str(problem), attempts=attempt)
        except MaxTurnsExceeded:
            return Outcome("gave up", "Triage ran out of steps.")
        return Outcome("gave up", last_attempt, attempts=attempt)


def shorten(text: str) -> str:
    """Cut the middle out of long output. The start says what broke, the end sums it up."""
    if len(text) <= SHOWN_TO_AGENT:
        return text
    half = SHOWN_TO_AGENT // 2
    return f"{text[:half]}\n...\n{text[-half:]}"


def say(step: str) -> None:
    print(f"\n=== {step} ===", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find, fix and test one bug.")
    parser.add_argument("repo", type=Path, help="folder of the repo to fix")
    parser.add_argument("test", help="the failing test, as pytest names it")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--budget", type=float, default=0.25, help="most to spend, in dollars")
    args = parser.parse_args(argv)

    budget = Budget(args.budget, args.model)
    try:
        outcome = asyncio.run(fix_bug(args.repo, args.test, budget))
    except (SandboxError, ValueError) as problem:
        outcome = Outcome("could not tell", str(problem))

    say("Result")
    print(f"{outcome.status.capitalize()} after {outcome.attempts} attempt(s).")
    print(f"Estimated cost: ${budget.spent:.4f}")
    print(outcome.detail)
    return 0 if outcome.status == "fixed" else 1


if __name__ == "__main__":
    sys.exit(main())
