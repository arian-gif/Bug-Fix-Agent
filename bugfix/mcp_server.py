"""Our MCP server: offers the repo tools to any AI app that speaks MCP.

Usage: python -m bugfix.mcp_server path/to/repo [--allow-edits]
"""

import argparse
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from bugfix import repo_tools


def make_server(root: Path, allow_edits: bool) -> MCPServer:
    server = MCPServer("repo-tools")

    def attempt(tool, *args) -> str:
        """Hand problems back as text, so the agent can read them and try again."""
        try:
            return tool(root, *args)
        except repo_tools.ToolProblem as problem:
            return f"Error: {problem}"

    @server.tool()
    def search_code(text: str) -> str:
        """Find every line of Python code containing this exact text."""
        return attempt(repo_tools.search_code, text)

    @server.tool()
    def find_symbol(name: str) -> str:
        """Find the file and lines where a function or class is defined."""
        return attempt(repo_tools.find_symbol, name)

    @server.tool()
    def read_file(path: str, start: int = 1) -> str:
        """Read up to 200 lines of a file, beginning at line `start`."""
        return attempt(repo_tools.read_file, path, start)

    if allow_edits:

        @server.tool()
        def edit_file(path: str, old: str, new: str) -> str:
            """Replace `old` with `new` in a file. `old` must match exactly one place."""
            return attempt(repo_tools.edit_file, path, old, new)

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--allow-edits", action="store_true")
    options = parser.parse_args()
    make_server(options.root, options.allow_edits).run()
