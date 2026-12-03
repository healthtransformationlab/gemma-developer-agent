"""E4B-vote: `start` with no arguments (a dict `args` breaks the small model's tool calls). Logic in attempt.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import attempt  # noqa: E402

sys.exit(attempt.main(["--command", "start"]))
