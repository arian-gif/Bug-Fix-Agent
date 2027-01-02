"""Checks against real Docker. Skipped on a PC without it, required in CI."""

import asyncio
import os
import shutil

import pytest

from bugfix.ai import Budget
from bugfix.loop import fix_bug
from bugfix.sandbox import build_image, run_tests
from tests.scripted import BAD_FIX, BROKEN_TEST, GOOD_FIX, PRACTICE, ScriptedModel, edit

pytestmark = pytest.mark.skipif(
    shutil.which("docker") is None and not os.environ.get("CI"),
    reason="Docker is not installed",
)

PROBES = '''
import os, socket, time
from pathlib import Path
import pytest

def test_no_network():
    with pytest.raises(OSError):
        socket.create_connection(("1.1.1.1", 443), timeout=3)

def test_not_root():
    assert os.getuid() != 0

def test_code_is_read_only():
    with pytest.raises(OSError):
        Path("/work/new.txt").write_text("x")

def test_no_host_secrets():
    assert "BUGFIX_FAKE_SECRET" not in os.environ

def test_sleeps():
    time.sleep(60)
'''


@pytest.fixture(scope="module")
def practice_image():
    return build_image(PRACTICE)


@pytest.fixture(scope="module")
def probe_image(tmp_path_factory):
    repo = tmp_path_factory.mktemp("probe")
    (repo / "pyproject.toml").write_text(
        '[project]\nname = "probe"\nversion = "0"\n[tool.setuptools]\npackages = []\n'
    )
    (repo / "test_probe.py").write_text(PROBES)
    return build_image(repo)


def test_practice_bug_is_reproduced(practice_image):
    result = run_tests(practice_image, "tests/test_cart.py::test_total_with_large_price")
    assert result.status == "failed", result.output
    assert "could not convert string to float: '1,299.00'" in result.output


def test_practice_has_exactly_one_failure(practice_image):
    assert "1 failed, 6 passed" in run_tests(practice_image).output


@pytest.mark.parametrize(
    "probe",
    ["test_no_network", "test_not_root", "test_code_is_read_only", "test_no_host_secrets"],
)
def test_container_is_locked_down(probe_image, probe, monkeypatch):
    monkeypatch.setenv("BUGFIX_FAKE_SECRET", "x")
    result = run_tests(probe_image, f"test_probe.py::{probe}")
    assert result.status == "passed", result.output


def test_slow_test_is_stopped(probe_image):
    assert run_tests(probe_image, "test_probe.py::test_sleeps", timeout=5).status == "timeout"


def test_loop_fixes_the_practice_bug_in_docker():
    model = ScriptedModel("Commas.", edit(BAD_FIX), "Tried.", edit(GOOD_FIX), "Fixed.")
    budget = Budget(1.0, "anthropic/claude-haiku-5-5")
    outcome = asyncio.run(fix_bug(PRACTICE, BROKEN_TEST, budget, model))
    assert (outcome.status, outcome.attempts) == ("fixed", 2), outcome.detail
