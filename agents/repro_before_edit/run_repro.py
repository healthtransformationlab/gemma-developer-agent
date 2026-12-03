"""Run /tmp/repro.py and print PASS or FAIL. Used via run_skill_script (#73)."""
from __future__ import annotations

import os
import runpy
import sys

DEFAULT = "/tmp/repro.py"


def main(argv: list[str] | None = None) -> int:
    path = os.environ.get("REPRO_PATH") or DEFAULT
    try:
        runpy.run_path(path, run_name="__main__")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if code == 0:
            print("PASS")
            return 0
        print("FAIL")
        return 1
    except Exception:
        print("FAIL")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())