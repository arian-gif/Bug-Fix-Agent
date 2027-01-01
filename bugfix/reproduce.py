"""Check that a bug is real by watching its test fail in the sandbox.

Usage: python -m bugfix.reproduce practice tests/test_cart.py::test_total_with_large_price
"""

import argparse
import sys
from pathlib import Path

from bugfix.sandbox import SandboxError, build_image, run_tests

REPRODUCED, NOT_REPRODUCED, COULD_NOT_TELL = 0, 1, 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Confirm that a test really fails.")
    parser.add_argument("repo", type=Path, help="folder of the repo to test")
    parser.add_argument("test", help="the failing test, as pytest names it")
    parser.add_argument("--timeout", type=int, default=60, help="seconds")
    args = parser.parse_args(argv)

    try:
        result = run_tests(build_image(args.repo), args.test, args.timeout)
    except (SandboxError, ValueError) as problem:
        print(f"Could not tell: {problem}", file=sys.stderr)
        return COULD_NOT_TELL

    print(result.output)
    if result.status == "failed":
        print("Reproduced: the test fails, so there is a bug to fix.")
        return REPRODUCED
    if result.status == "passed":
        print("Not reproduced: the test passes here.")
        return NOT_REPRODUCED
    print(f"Could not tell: the test run ended with '{result.status}'.")
    return COULD_NOT_TELL


if __name__ == "__main__":
    sys.exit(main())
