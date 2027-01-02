import pytest

from bugfix import repo_tools as tools


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "tests").mkdir(parents=True)
    (root / "app.py").write_bytes(b"def add(a, b):\r\n    return a - b\r\n")
    (root / "tests" / "test_app.py").write_text("def test_add():\n    assert add(1, 1) == 2\n")
    (root / "pyproject.toml").write_text("x = 1\n")
    (root / ".env").write_text("SECRET=1\n")
    (tmp_path / "outside.py").write_text("x = 1\n")
    return root


def test_search_and_find(repo):
    assert tools.search_code(repo, "a - b") == "app.py:2: return a - b"
    assert tools.find_symbol(repo, "add") == "app.py:1-2"


def test_read_shows_line_numbers(repo):
    assert tools.read_file(repo, "app.py", 2) == "2:     return a - b"


@pytest.mark.parametrize("path", ["../outside.py", ".env", "missing.py"])
def test_cannot_read_outside_the_repo_or_hidden_files(repo, path):
    with pytest.raises(tools.ToolProblem):
        tools.read_file(repo, path)


@pytest.mark.parametrize("path", ["tests/test_app.py", "pyproject.toml", "../outside.py"])
def test_cannot_edit_tests_settings_or_other_folders(repo, path):
    with pytest.raises(tools.ToolProblem):
        tools.edit_file(repo, path, "1", "2")


@pytest.mark.parametrize("old", ["", "not there", "a"])
def test_edit_must_match_exactly_once(repo, old):
    with pytest.raises(tools.ToolProblem):
        tools.edit_file(repo, "app.py", old, "x")


def test_edit_keeps_windows_line_endings_and_shows_in_the_diff(repo, tmp_path):
    copy = tmp_path / "copy"
    tools.copy_repo(repo, copy)
    tools.edit_file(copy, "app.py", "a - b", "a + b")
    assert (copy / "app.py").read_bytes() == b"def add(a, b):\r\n    return a + b\r\n"
    diff = tools.make_diff(repo, copy)
    assert "-    return a - b\n+    return a + b" in diff

    tools.copy_repo(repo, copy)
    assert tools.make_diff(repo, copy) == ""
