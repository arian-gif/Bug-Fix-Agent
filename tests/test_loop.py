"""Runs the whole loop with a scripted model and our real MCP server.

Docker is replaced by plain pytest, which is safe here because we wrote both fixes.
"""

import asyncio
import os
import subprocess
import sys

import pytest

from bugfix import loop, verify
from bugfix.ai import Budget
from bugfix.sandbox import STATUS_BY_EXIT_CODE, TestResult
from tests.scripted import BAD_FIX, BROKEN_TEST, GOOD_FIX, PRACTICE, ScriptedModel, edit

MODEL_NAME = "anthropic/claude-haiku-5-5"


def run_without_docker(image, test=None, timeout=60, code=None):
    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--tb=short"]
    done = subprocess.run(
        command + ([test] if test else []),
        cwd=code,
        capture_output=True,
        text=True,
        timeout=timeout,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    return TestResult(
        STATUS_BY_EXIT_CODE.get(done.returncode, "error"), done.returncode, done.stdout
    )


@pytest.fixture(autouse=True)
def no_docker(monkeypatch):
    monkeypatch.setattr(loop, "build_image", lambda repo: "image")
    monkeypatch.setattr(loop, "run_tests", run_without_docker)
    monkeypatch.setattr(verify, "run_tests", run_without_docker)


def fix(model, limit=1.0, test=BROKEN_TEST):
    return asyncio.run(loop.fix_bug(PRACTICE, test, Budget(limit, MODEL_NAME), model))


def test_learns_from_a_bad_fix():
    original = (PRACTICE / "shop/prices.py").read_text()
    model = ScriptedModel(
        ("read_file", {"path": "shop/prices.py"}),
        "parse_price cannot handle commas.",
        edit(BAD_FIX),
        "Kept the part before the comma.",
        edit(GOOD_FIX),
        "Removed the commas.",
    )
    outcome = fix(model)

    assert (outcome.status, outcome.attempts) == ("fixed", 2)
    assert outcome.detail == "Removed the commas."
    assert GOOD_FIX in outcome.diff and BAD_FIX not in outcome.diff
    # The second attempt was shown the first one and the error it caused.
    assert "6.0 == 1304.0" in model.seen[4] and "text.split" in model.seen[4]
    # Only the Patch Agent is offered the edit tool.
    assert "edit_file" not in model.tools[0] and "edit_file" in model.tools[2]
    # The real repo is untouched.
    assert (PRACTICE / "shop/prices.py").read_text() == original


def test_gives_up_after_three_retries():
    model = ScriptedModel("Commas.", *[edit(BAD_FIX), "Done."] * 4)
    outcome = fix(model)
    assert (outcome.status, outcome.attempts) == ("gave up", 4)
    assert model.steps == []


def test_a_fix_that_breaks_another_test_is_rejected():
    special_case = edit("1304.0 if ',' in text else 0.0")  # only pleases the broken test
    model = ScriptedModel("Commas.", special_case, "Done.", edit(GOOD_FIX), "Done.")
    assert fix(model).attempts == 2
    assert "broke other tests: tests/test_cart.py::test_small_total" in model.seen[3]


def test_editing_the_test_is_refused(monkeypatch):
    monkeypatch.setattr(loop, "MAX_RETRIES", 0)
    cheat = ("edit_file", {"path": "tests/test_cart.py", "old": "1304.0", "new": "6.0"})
    model = ScriptedModel("Commas.", cheat, "Done.")
    outcome = fix(model)
    assert outcome.status == "gave up"
    assert "not a test" in model.seen[2]


def test_stops_when_the_money_runs_out():
    model = ScriptedModel("Commas.", edit(BAD_FIX), "Done.")
    outcome = fix(model, limit=0.0000001)
    assert outcome.status == "over budget"
    assert len(model.seen) == 1


def test_a_passing_test_costs_nothing():
    model = ScriptedModel()
    assert fix(model, test="tests/test_cart.py::test_empty_cart").status == "not reproduced"
    assert model.seen == []
