"""What the agents can do to a repo: search it, read it, and edit it within limits."""

import ast
import shutil
from difflib import unified_diff
from pathlib import Path

SKIPPED_FOLDERS = {"__pycache__", "node_modules", "venv"}
MAX_MATCHES = 50
MAX_LINES = 200


class ToolProblem(Exception):
    """Something the agent did wrong. The message is shown to the agent."""


def copy_repo(repo: Path, destination: Path) -> None:
    """Copy a repo, or put an already copied one back to how it was."""
    shutil.copytree(
        repo,
        destination,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".git", ".venv", *SKIPPED_FOLDERS),
    )


def search_code(root: Path, text: str) -> str:
    """Find every line of Python that contains the text."""
    if not text.strip():
        raise ToolProblem("Give some text to search for.")
    matches = []
    for path in _python_files(root):
        for number, line in enumerate(_read(path).splitlines(), 1):
            if text in line:
                matches.append(f"{_name(root, path)}:{number}: {line.strip()[:200]}")
                if len(matches) == MAX_MATCHES:
                    return "\n".join([*matches, "Stopped here. Search for something narrower."])
    return "\n".join(matches) or "No matches."


def find_symbol(root: Path, name: str) -> str:
    """Find where a function or class is defined."""
    places = []
    for path in _python_files(root):
        try:
            tree = ast.parse(_read(path))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            is_definition = isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
            if is_definition and node.name == name:
                places.append(f"{_name(root, path)}:{node.lineno}-{node.end_lineno}")
    return "\n".join(places[:MAX_MATCHES]) or "No function or class has that name."


def read_file(root: Path, path: str, start: int = 1) -> str:
    """Read part of a file, with line numbers."""
    lines = _read(_inside(root, path)).splitlines()
    start = max(start, 1)
    shown = lines[start - 1 : start - 1 + MAX_LINES]
    if not shown:
        return f"Nothing there. The file has {len(lines)} lines."
    numbered = [f"{number}: {line}" for number, line in enumerate(shown, start)]
    last = start + len(shown) - 1
    if last < len(lines):
        numbered.append(f"{len(lines) - last} more lines. Read again from line {last + 1}.")
    return "\n".join(numbered)


def edit_file(root: Path, path: str, old: str, new: str) -> str:
    """Replace one exact piece of code."""
    target = _inside(root, path)
    if target.suffix != ".py" or _is_test(target.relative_to(root.resolve())):
        raise ToolProblem("You can only edit Python code that is not a test.")
    try:
        code = target.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ToolProblem("That file is not UTF-8, so editing it could damage it.") from None
    count = code.count(old) if old else 0
    if count != 1:
        raise ToolProblem(
            f"The old text appears {count} times and must appear exactly once. "
            "Copy it from the file without line numbers, and add nearby lines if needed."
        )
    line_ending = "\r\n" if b"\r\n" in target.read_bytes() else "\n"
    target.write_text(code.replace(old, new), encoding="utf-8", newline=line_ending)
    return f"Edited {path}."


def make_diff(before: Path, after: Path) -> str:
    """Show what changed between two copies of a repo."""
    parts = []
    for path in _python_files(after):
        name = _name(after, path)
        old = _read(before / name).splitlines()
        new = _read(path).splitlines()
        parts += unified_diff(old, new, f"a/{name}", f"b/{name}", lineterm="")
    return "\n".join(parts)


def _inside(root: Path, path: str) -> Path:
    """Turn a path from the agent into a real one, refusing anything outside the repo."""
    root = root.resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root):
        raise ToolProblem("That path is outside the repo.")
    if any(part.startswith(".") for part in target.relative_to(root).parts):
        raise ToolProblem("Hidden files are off limits.")
    if not target.is_file():
        raise ToolProblem(f"There is no file at {path}.")
    return target


def _is_test(path: Path) -> bool:
    name = path.name
    return (
        any(folder in ("test", "tests") for folder in path.parts[:-1])
        or name.startswith("test_")
        or name.endswith("_test.py")
        or name == "conftest.py"
    )


def _python_files(root: Path) -> list[Path]:
    files = []
    for path in sorted(root.rglob("*.py")):
        folders = path.relative_to(root).parts
        skipped = any(part.startswith(".") or part in SKIPPED_FOLDERS for part in folders)
        if not skipped and path.is_file() and not path.is_symlink():
            files.append(path)
    return files


def _name(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")
