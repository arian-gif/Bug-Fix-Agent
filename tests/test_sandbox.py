"""Tests for our own code. Docker is faked here, so these run anywhere."""

import subprocess

import pytest

from bugfix import reproduce, sandbox


def fake_docker(monkeypatch, exit_code=0, output=b""):
    calls = []

    def run(command, timeout):
        calls.append(command)
        return subprocess.CompletedProcess(command, exit_code, output)

    monkeypatch.setattr(sandbox, "_run", run)
    return calls


@pytest.mark.parametrize(
    "exit_code, status",
    [(0, "passed"), (1, "failed"), (2, "error"), (4, "error"), (5, "error"), (137, "error")],
)
def test_exit_codes(monkeypatch, exit_code, status):
    fake_docker(monkeypatch, exit_code, b"1 passed")
    assert sandbox.run_tests("image").status == status


@pytest.mark.parametrize("output", [b"", b"1 skipped in 0.01s"])
def test_exit_0_without_a_passing_test_is_not_a_pass(monkeypatch, output):
    fake_docker(monkeypatch, 0, output)
    assert sandbox.run_tests("image").status == "error"


def test_edited_code_is_mounted_read_only(monkeypatch, tmp_path):
    calls = fake_docker(monkeypatch)
    sandbox.run_tests("image", code=tmp_path)
    mount = calls[0][calls[0].index("--mount") + 1]
    assert mount == f"type=bind,source={tmp_path.resolve()},target=/work,readonly"


def test_container_that_does_not_start_is_not_a_test_result(monkeypatch):
    fake_docker(monkeypatch, 125, b"no such image")
    with pytest.raises(sandbox.SandboxError, match="no such image"):
        sandbox.run_tests("image")


def test_timeout_removes_the_container(monkeypatch):
    calls = []

    def run(command, timeout):
        calls.append(command)
        if command[1] == "run":
            raise subprocess.TimeoutExpired(command, timeout, output=b"still going")

    monkeypatch.setattr(sandbox, "_run", run)
    result = sandbox.run_tests("image", timeout=1)
    assert (result.status, result.output) == ("timeout", "still going")
    name = calls[0][calls[0].index("--name") + 1]
    assert calls[1] == ["docker", "rm", "-f", name]


def test_test_name_cannot_be_an_option(monkeypatch):
    calls = fake_docker(monkeypatch)
    with pytest.raises(ValueError):
        sandbox.run_tests("image", "--pdb")
    assert calls == []


def test_long_output_keeps_the_end(monkeypatch):
    fake_docker(monkeypatch, 1, b"x" * 50_000 + b"1 failed")
    output = sandbox.run_tests("image").output
    assert len(output) == sandbox.MAX_OUTPUT
    assert output.endswith("1 failed")


@pytest.mark.parametrize("status, expected", [("failed", 0), ("passed", 1), ("error", 2), ("timeout", 2)])
def test_reproduce_exit_codes(monkeypatch, status, expected):
    monkeypatch.setattr(reproduce, "build_image", lambda repo: "image")
    monkeypatch.setattr(
        reproduce, "run_tests", lambda *args: sandbox.TestResult(status, None, "")
    )
    assert reproduce.main(["practice", "tests/test_cart.py"]) == expected
