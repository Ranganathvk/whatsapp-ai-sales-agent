#!/usr/bin/env python3
"""Run S1 acceptance tests and print a success evaluation for the workspace core."""

import subprocess
import sys


def main() -> int:
    print("=== Workspace core (S1) evaluation ===\n")
    cmd = [sys.executable, "-m", "pytest", "tests/test_s1_acceptance.py", "-v", "--tb=short"]
    result = subprocess.run(cmd, cwd=None)
    print()
    if result.returncode == 0:
        print("RESULT: PASS — S1 core meets linked acceptance scenarios (AC-001, AC-002, AC-003, AC-008).")
        print("Next: S2 assistant policy (hours, cap, pause, enable gates).")
    else:
        print("RESULT: FAIL — fix failures above before marking S1-T07 Done in Notion.")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())