"""Entry point for Claude Desktop / Claude Code. Works from any working directory."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)

from edgelab.mcp_server import main  # noqa: E402

main()
